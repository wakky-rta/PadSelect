#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Offline P2SLOT01 tests. Run with Python 3.9+ and no -O.

python -B tests/test_p2slot01.py path/to/patched/m3nu.bin path/to/Savestate2snes-Plus31-v0.5.1

Executes the 65C816 code in the menu and the exact six fixed v0.5.1 PC
clients via qa_cpu. Reads only source .inc files, never launches the PC app
or imports its Python. Host sequencing, MCU completion, 320 KiB transfers,
SD slots and controller registers are modeled in memory. No USB, device,
game, SD access, real timing, video/audio or reset emulation. The optional
--mcu-source test additionally compiles the original MCU polling routine on
Linux with cc, with hardware and timing replaced by synthetic samples.
"""
import argparse
import hashlib
import re
import struct
from copy import copy
from itertools import product
from pathlib import Path

from qa_cpu import Cart, PAD, SOURCE, PAD2, CUR, CFG, CTRL, DUAL, SLOT, M, MENU, ORIGINAL


if not __debug__:
    raise SystemExit('Please run without -O: this test requires all assertions.')

TAG, AJR, DIAG = 0xFF01B8, 0xF90700, 0xFF0C02
WITNESS, REQUEST, STATE = 0xFF023F, 0xFE1000, 0xFE100C
SAVEKEY, LOADKEY, SLOTKEY = 0xFE1002, 0xFE1004, 0xFE1010
OLD_SHA = '5b3e4590708757cef79996ab754bfac9a8d3a084e6c80175b3ba5ebb07a268ee'
MASK, RESIDENT, NMI = 0xFF0716, 0xFF071B, 0xF90440
SEL, AREA = 0xDF0040, 0xDF0100
COUNT, RESULT, WARM, PHASE = 0xDF0240, 0xDF0242, 0xDF0244, 0xDF0248
SIG, INIT = 0x1F516, 0xB22A
DESC = b'P2SLOT01' + bytes.fromhex('00 28 00 21 00 24 00 22')
JSL = bytes.fromhex('22 26 f5 c1')
# 1P pad / mouse speed 0, 1, 2. 2P is always empty ($421A = 0) on success.
IDLES, FLAGS = (0, 1, 0x11, 0x21), (0, 1, 0x55)
PULSE = {'save4':0x1010, 'load4':0x1020, 'switch1':0x2800,
         'switch2':0x2100, 'switch3':0x2400, 'switch4':0x2200}
NAME = {0x1010:'save', 0x1020:'load', 0x2800:'slot1',
        0x2100:'slot2', 0x2400:'slot3', 0x2200:'slot4'}
# These are digests of decoded byte strings, not text-file digests.
DIGEST = {
    'save4':   '3cf8956a3b0c97cd5bff153e2a7eff5d23bf886853adbe0cadb16f9b9691a0d3',
    'load4':   '4353a759006f64fd95890064fff54d7307f64b73e9cb926777d591ea65fed61d',
    'switch1': 'a3cb02cc8e1fc63e0907f3d7c4e2dccfa36db667d3ff63829650b2d5a3440b92',
    'switch2': '875fcbfe13b2fb4a8865b1b4a8f8a3ace6f4918cf86be23f07cbfc67a43b38e5',
    'switch3': 'b6ce187d2ab5ffc767964441af3806bb7c71c4cf4ab1b2452b98c9a0947b29e3',
    'switch4': '5ce5ae6aee0bd6d333d50bc04726c87a1cc5ce0b7eb6a7fcf058b38a19c1ea0d'
}


def read_clients(root):
    for folder in ('source/Plus31/plus31', 'Plus31/plus31', 'plus31', '.'):
        source = root / folder
        if (source/'cpu'/'switch1.inc').is_file():
            break
    else:
        raise SystemExit('Point the second argument to the unpacked Savestate2snes Plus31 v0.5.1 folder.')
    direct = (source/'direct.inc').read_text(encoding='utf-8')
    pulses = (source/'pulses.inc').read_text(encoding='utf-8')
    assert all(item in direct for item in
               ('C1F516', 'C0B22A', DESC.hex(), JSL.hex(), 'P2SLOT01')), 'Need PC v0.5.1'
    images = {}
    for name, digest in DIGEST.items():
        lines = (source/'cpu'/(name+'.inc')).read_text(encoding='ascii').splitlines()
        assert len(lines)==20 and all(re.fullmatch(r'"[a-fA-F0-9]{32}"', line) for line in lines)
        images[name] = bytes.fromhex(''.join(s[1:-1] for s in lines))
        assert len(images[name])==320 and digest in pulses
        assert hashlib.sha256(images[name]).hexdigest()==digest, name
    return images


def profile(image):
    return (len(image)==0x80000 and image[SIG:SIG+16]==DESC and image[INIT:INIT+4]==JSL)


def host_decision(image, start, pad=2, slot_pad=2, action='F9', *, menu=True,
                  buttons=True, second=True, auto=True, keys=(0x1010,0x1020,0x2000,0x4230)):
    """Model input-related direct.inc preflight in an otherwise valid A5 session."""
    return (menu and buttons and second and keys==(0x1010,0x1020,0x2000,0x4230)
            and start in range(1,5) and pad in (1,2) and slot_pad in (1,2)
            and (start==4 or (slot_pad==2 and profile(image)))
            and (action=='F7' or pad==2) and (auto or (start==4 and action=='F7')))


def check_profile(image):
    assert profile(image), 'P2SLOT01 table or JSL missing'
    # Each damaged byte must fail before selecting any slot. Also try the old JSL.
    for off in [*range(SIG,SIG+16), *range(INIT,INIT+4), None]:
        broken = bytearray(image)
        if off is None:
            broken[INIT:INIT+4] = bytes.fromhex('22 16 f5 c1')
        else:
            broken[off] ^= 1
        for start in (1,2,3):
            assert not host_decision(broken,start)
        assert host_decision(broken,4)
    for start in range(1,5):
        assert not host_decision(image,start,pad=1)
        assert host_decision(image,start,slot_pad=1)==(start==4)
        assert host_decision(image,start,pad=1,action='F7')
        for action in ('F5','F7','F9'):
            for bad in ({'buttons':False},{'menu':False},{'second':False},
                        {'keys':(0x0050,0x0060,0x2000,0x4230)}):
                assert not host_decision(image,start,action=action,**bad)
            assert host_decision(image,start,action=action,auto=False)==(start==4 and action=='F7')
    print('PASS modeled PC profile: both regions, 20 corruptions, stale JSL and port checks')


def fresh(image, flag=0x55):
    c=Cart(image,5,dual=True,auto=True,flag=flag)
    c.put(SEL+1,0x5a,1)
    c.put(NMI,0xfffe)  # exercise a real 16-bit tick wrap during the first call
    assert c.frame(0,0) is None
    assert (c.byte(CFG),c.byte(CTRL),c.byte(DUAL),c.byte(TAG))==(1,1,1,0xa5)
    assert c.byte(CTRL+1)==flag
    return c


def clone(c):
    other=copy(c)
    other.ram=c.ram.copy()
    other.writes=set()
    return other


def ext(c,word):
    c.put(PAD,word)
    c.put(SOURCE,1)
    c.put(PAD2,0)


def check_filter(image):
    ready=fresh(image)
    assert ready.byte(WITNESS)==2
    c=clone(ready)
    observed=set()
    for v in range(65536):
        ext(c,v)
        allowed=c.allowed()
        assert c.a&255==int(allowed), ('gate A/Z mismatch',hex(v))
        if allowed:
            observed.add(v)
    assert observed==set(NAME), ('unexpected gate results',sorted(observed^set(NAME))[:10])
    print('PASS actual external gate: 65536 words, exactly 6 accepted and 65530 refused')
    invalid=[(SOURCE,0,2),(SOURCE,0x101,2),(AJR,0x80,1),(TAG,0,1),
             (TAG,0xa4,1),(DUAL,0,1),(CFG,5,1),(CTRL,5,1),(CTRL,0,1),
             (WITNESS,0,1),(WITNESS,1,1),(PAD2,1,2),(PAD2,0xffff,2),
             (SAVEKEY,0x0050,2),(LOADKEY,0x0060,2),(SLOTKEY,0x4000,2)]
    n=0
    for key,(address,value,width) in product(NAME,invalid):
        c=clone(ready)
        ext(c,key)
        c.put(address,value,width)
        assert not c.allowed(),('unexpected gate acceptance',hex(key),hex(address),value)
        # Same case at the real handler entry. Never pre-seed CUR with the target.
        c=clone(ready)
        ext(c,key)
        c.put(address,value,width)
        assert c.dispatch() is None,('bad context was not rejected',hex(key),hex(address),value)
        n+=1
    for key in NAME:
        c=Cart(image,5)
        ext(c,key)
        # ss_init has not run yet. Dispatching would run it, so call the gate only.
        assert c.get(REQUEST)==0x0101 and not c.allowed()
    # The original menu is probed *before* allowed(). Its mask remains active.
    # No real fixed callback can supply these extra menu-opening combinations.
    # Cart.dispatch() enters the state handler with NMI_CMD=0, as for a WRAM client
    # after physical-pad arbitration. It does not emulate an FPGA command decoder.
    overlays=0
    for v in range(65536):
        c=clone(ready)
        ext(c,v)
        result=c.dispatch()
        expected='menu' if v&MENU==MENU else NAME.get(v)
        assert result==expected,('unexpected dispatch',hex(v),result)
        overlays+=int(result=='menu')
    assert overlays==4096
    print('PASS forced handler: 65536 words, 6 state actions, 4096 legacy menu matches, '
          '%d bad-context rejections plus 6 pre-init gate rejections'%n)


def read_area(c):
    return bytes(c.byte(AREA+i) for i in range(352))


def write_area(c,block):
    assert len(block)==352
    for i,value in enumerate(block):
        c.put(AREA+i,value,1)


def pack_client(c,code):
    # Same 352-byte format as Plus31 v0.5.1 pulses.inc clientImage().
    # Deterministic per-test filler allows checking ownership and the restore.
    return (code+struct.pack('<9H',0,0,0,c.get(NMI),0,c.byte(MASK),c.byte(RESIDENT),
                             c.get(CTRL),c.byte(SLOT))+b'P204'+bytes(range(10)))


def run_client(c,idle=0,pad2=0,advance=1):
    c.hx(idle,pad2)
    c.put(NMI,(c.get(NMI)+advance)&65535)
    assert c.byte(SEL)==1
    c.writes.clear()
    c.call(AREA,a=0xC0DE,p=M)
    assert c.p==M and c.a==0xC0DE and c.byte(SEL+1)==0x5a
    permitted={SEL,PAD,PAD+1,SOURCE,SOURCE+1,*range(COUNT,WARM+2),PHASE,PHASE+1}
    assert c.writes<=permitted,('unexpected PC callback writes',c.writes-permitted)


def known_before(c):
    # pulses.inc knownBefore(), evaluated on the live menu bytes.
    if c.get(REQUEST) or c.get(STATE) or c.byte(DIAG-1):
        return False
    keys=tuple(c.get(addr) for addr in (SAVEKEY,LOADKEY,SLOTKEY))
    if keys!=(0x1010,0x1020,0x2000) or c.byte(CTRL) not in (1,3):
        return False
    flag,last=c.byte(CTRL+1),c.get(DIAG)
    return (flag in (0,1) or
            (flag==0x55 and (not last or last==PULSE.get('switch'+str(c.byte(SLOT))))))


def pulse(c,images,op,idle,lag=0,gate=None):
    """Issue one PC request against the current menu state, then model MCU completion."""
    start=c.byte(SLOT)
    flag=c.byte(CTRL+1)
    prior=(c.byte(MASK),c.byte(RESIDENT))
    assert not c.byte(SEL) and c.get(CTRL)==(flag<<8|1) and known_before(c)
    assert (op!='switch'+str(start) and
            (op.startswith('switch') or start==4))
    c.hx(idle,0)
    assert c.get(PAD)==idle and not c.get(SOURCE) and not c.get(PAD2)
    saved=read_area(c)
    block=pack_client(c,images[op])
    write_area(c,block)
    assert read_area(c)==block
    c.put(SEL,1,1)
    samples=[]
    if gate:
        assert 1<=lag<=7
        gate.hook_gate_arm(1,1)
        assert not gate.poll(0,0,0)
    # Skip lag handler calls to simulate a closed MCU gate for initial markers.
    while c.byte(SEL) and len(samples)<12:
        run_client(c,idle)
        samples.append(c.get(PAD))
        assert c.get(SOURCE)==1 and c.get(PAD2)==0,(op,samples)
        if gate:
            # The MCU sees its first marker at sample 'lag'. Two identical
            # reads open the gate. Its grace period must span the neutral.
            seen=samples[-1] if len(samples)>=lag else 0
            assert gate.poll(seen,2*len(samples),0)==int(len(samples)>lag)
        if len(samples)<=lag:
            assert c.byte(SEL) and c.get(PAD)==1
            continue
        stack=c.s
        result=c.dispatch()
        assert c.get(CUR)==samples[-1], (op,samples,c.get(CUR))
        if c.byte(SEL):
            assert not result and not c.get(COUNT)
        else:
            assert result==NAME[PULSE[op]], (op,result,samples,start)
            if result in ('save','load'):
                # dispatch() stops at the first instruction of save/load. The
                # state dump, restore and game return itself are not executed.
                c.s=stack
    assert samples==[1]*max(2,lag+1)+[0,PULSE[op]],(op,samples,lag)
    if gate:
        assert gate.poll(0,200,0)==0
    assert not c.byte(SEL) and c.get(COUNT)==c.get(RESULT)==1 and c.get(PHASE)==2
    assert c.get(WARM)==len(samples)-2
    assert c.get(DIAG)==PULSE[op] and c.byte(CTRL+1)==flag
    assert (c.byte(MASK),c.byte(RESIDENT))==prior
    assert c.byte(TAG)==0xa5 and c.byte(CFG)==c.byte(CTRL)==c.byte(DUAL)==1
    # Slots change only via the real handler's busy bit and MCU_CMD. The model
    # acknowledges the request without rewriting a slot before that command.
    if op.startswith('switch'):
        target=int(op[-1])
        assert c.byte(SLOT)==(target|128) and c.byte(0x2a00)==0x41 and c.byte(0x2a04)==target
        c.put(SLOT,target,1)
        if c.byte(MASK)&(1<<(target-1)):
            c.put(RESIDENT,target,1)
    else:
        assert c.byte(SLOT)==4 and not c.byte(0x2a00)
        c.put(CTRL+1,int(op=='load4'),1)
        if op=='save4':
            c.put(MASK,c.byte(MASK)|8,1)
            c.put(RESIDENT,4,1)
    live=read_area(c)
    assert (live[:320],live[326:328],live[330:])==(block[:320],block[326:328],block[330:])
    write_area(c,saved)
    assert read_area(c)==saved
    assert c.byte(AREA-1)==0x37 and c.byte(AREA+352)==0x59
    for _ in range(2):
        assert c.frame(idle,0) is None
        assert c.get(CUR)==idle and c.byte(SEL)==0
    assert c.get(DIAG)==PULSE[op] and c.byte(CTRL+1)==(flag if op.startswith('switch') else int(op=='load4'))
    return result


def setup(image,slot,mask,flag):
    c=fresh(image,flag)
    c.put(SLOT,slot,1)
    c.put(MASK,mask,1)
    c.put(RESIDENT,slot if mask&(1<<(slot-1)) else 0,1)
    c.put(AREA-1,0x37,1)
    c.put(AREA+352,0x59,1)
    write_area(c,bytes((i*13+slot)&255 for i in range(352)))
    return c


def direct_actions(image,images):
    n=0
    for op,idle,flag in product(PULSE,IDLES,FLAGS):
        starts=[4] if not op.startswith('switch') else [s for s in range(1,5) if s!=int(op[-1])]
        for start in starts:
            c=setup(image,start,15,flag)
            pulse(c,images,op,idle)
            n+=1
    assert n==168
    print('PASS 6 real v0.5.1 callbacks through the menu, %d combinations'%n)
    for op,lag in product(PULSE,(1,3,7)):
        c=setup(image,1 if op=='switch4' else 4,15,0x55)
        pulse(c,images,op,0,lag)
    print('PASS delayed opening of the modeled MCU handler gate: 18 cases')


SIZE=320*1024
PAYLOADS=[bytes([i])*SIZE for i in range(7)]


def roundtrip(image,images,action,start,mask,flag,idle):
    # The variable state of the console, temporary RAM and mock SD are distinct.
    assert host_decision(image,start,action=action)
    c=setup(image,start,mask,flag)
    original=read_area(c)
    sd={i:PAYLOADS[i] for i in range(1,5) if mask&(1<<(i-1))}
    before=sd.copy()
    live=PAYLOADS[5]
    uploaded=PAYLOADS[6]
    resident=sd.get(start)
    captured=None
    operations=[]
    def send(name):
        operations.append(pulse(c,images,name,idle))
    if start!=4:
        send('switch4')
        resident=sd.get(4,resident)
    assert c.byte(SLOT)==4
    if action=='F9':
        send('save4')
        sd[4]=resident=live
    assert c.byte(RESIDENT)==4 and c.byte(MASK)&8
    if action=='F5':
        resident=bytes(bytearray(uploaded))
        assert len(resident)==SIZE and resident==uploaded
        send('load4')
        live=resident
    else:
        captured=bytes(bytearray(resident))
        assert len(captured)==SIZE and captured==resident
    if start!=4:
        send('switch'+str(start))
        resident=sd.get(start,resident)
    expected={'F9':['save'],'F5':['load'],'F7':[]}[action]
    if start!=4:
        expected=['slot4',*expected,'slot'+str(start)]
    assert operations==expected
    assert c.byte(SLOT)==start
    assert c.byte(RESIDENT)==(start if start in sd else 4)
    if start in sd and start!=4:
        assert resident==before[start]
    assert c.byte(MASK)==(mask|8)
    assert live==(uploaded if action=='F5' else PAYLOADS[5])
    assert captured==({'F9':PAYLOADS[5],'F5':None,'F7':before.get(4)}[action])
    assert sd==({**before,4:PAYLOADS[5]} if action=='F9' else before)
    assert not c.byte(SEL) and read_area(c)==original
    assert c.byte(CTRL+1)=={'F9':0,'F5':1,'F7':flag}[action]
    return len(operations)


def check_routes(image,images):
    routes=total=0
    for action,start,flag,idle in product(('F9','F5','F7'),range(1,5),FLAGS,IDLES):
        masks={15}
        if start!=4:
            masks.add(15^(1<<(start-1)))  # empty original slot
        if action=='F9':
            masks.add(7)  # this run creates slot 4
        for mask in sorted(masks):
            total+=roundtrip(image,images,action,start,mask,flag,idle)
            routes+=1
    print('PASS %d simulated F9/F5/F7 routes, %d one-shot commands and 352-byte restores'%(routes,total))


def check_refusal(image,images):
    # The callback itself must stop without a pulse, release SEL, leave slot &
    # resident state unchanged, and never retry or set a physical P2 value.
    reasons={'same':2,'changed':2,'resident':2,'slot':2,'slot-busy':2,
             'load-stale':2,'load-missing':2,'repeated':3,'held':4,
             'busy1':4,'busy2':4,'invalid2':4,'ntt2':4,'mouse2':4,
             'flag':5,'requests':5,'state':5,'remap':5,'remap-slot':5,
             'expired':6,'no-history':7,'no-neutral':7}
    count=0
    for op,fault in product(PULSE,reasons):
        start=1 if op=='switch4' else 4
        if fault=='same':
            if not op.startswith('switch'):
                continue
            start=int(op[-1])
        c=setup(image,start,15,0x55)
        if fault.startswith('load-'):
            if op!='load4':
                continue
            # Test the actual load-specific checks with matching snapshots.
            c.put(RESIDENT if fault=='load-stale' else MASK,3 if fault=='load-stale' else 7,1)
        original=read_area(c)
        write_area(c,pack_client(c,images[op]))
        c.put(SEL,1,1)
        changes={
            'changed':(MASK,7,1),'flag':(CTRL+1,1,1),'resident':(RESIDENT,2,1),
            'slot':(SLOT,2,1),'slot-busy':(SLOT,start|128,1),'repeated':(COUNT,1,2),
            'held':(CUR,PULSE[op],2),'requests':(REQUEST,1,2),'state':(STATE,1,2),
            'remap':(SAVEKEY,0x0050,2),'remap-slot':(SLOTKEY,0x4000,2)
        }
        if fault in changes:
            c.put(*changes[fault])
        if fault=='remap':
            c.put(LOADKEY,0x0060)
        before=(c.byte(SLOT),c.byte(RESIDENT),c.byte(MASK),c.get(CTRL))
        for tick in range(10):
            p1=0x100 if fault=='busy1' else 0
            p2={'busy2':0x200,'invalid2':0xffff,'ntt2':4,'mouse2':0x11}.get(fault,0)
            run_client(c,p1,p2,advance=30 if fault=='expired' else 1)
            assert c.get(PAD) not in NAME and c.get(COUNT)==int(fault=='repeated')
            assert c.get(PAD2)==p2,('physical sample changed',op,fault)
            if not c.byte(SEL):
                break
            assert fault in ('no-history','no-neutral')
            if fault=='no-neutral' and c.get(PAD)==1:
                assert c.dispatch() is None
        expected=reasons[fault]
        assert not c.byte(SEL) and c.get(RESULT)==expected,(op,fault,c.get(RESULT))
        assert before==(c.byte(SLOT),c.byte(RESIDENT),c.byte(MASK),c.get(CTRL))
        write_area(c,original)
        assert read_area(c)==original
        count+=1
    print('PASS actual client refusal and release, %d cases'%count)


def check_previous(old,images):
    assert hashlib.sha256(old).hexdigest()==OLD_SHA and not profile(old)
    for start,action in product(range(1,5),('F5','F7','F9')):
        assert host_decision(old,start,action=action)==(start==4)
    for op,idle,flag in product(('save4','load4'),IDLES,FLAGS):
        pulse(setup(old,4,15,flag),images,op,idle)
    for target in range(1,5):
        c=fresh(old)
        ext(c,PULSE['switch'+str(target)])
        assert not c.allowed() and c.dispatch() is None
    print('PASS old A5 menu: 24 save/load calls at slot 4, 4 external slot words blocked')


def cold_boot(gate,image,images):
    # Begin before the first call to ss_init. Port 2 stays at 0000. The gate
    # cannot open on an idle 1P pad alone. A mouse ID or a matching Select +
    # direction on 1P wakes it. The latter must NOT execute a slot request.
    count=0
    for start,idle,flag in product(range(1,5),IDLES,FLAGS):
        c=Cart(image,5,flag=flag)
        c.put(SLOT,start,1)
        c.put(MASK,15,1)
        c.put(RESIDENT,start,1)
        c.put(SEL+1,0x5a,1)
        c.put(AREA-1,0x37,1)
        c.put(AREA+352,0x59,1)
        gate.hook_gate_arm(1,1)
        for t in (0,2):
            c.hx(0,0)
            assert not gate.poll(c.get(PAD),t,0) and not known_before(c)
        assert c.get(REQUEST)==0x0101 and c.byte(CTRL)==5 and c.byte(TAG)==0
        key=idle or PULSE['switch'+str(start)]
        for t in (4,6):
            c.hx(key,0)
            assert not c.get(PAD2) and not c.get(SOURCE)
            assert gate.poll(c.get(PAD),t,0)==int(t==6)
        assert c.dispatch() is None and c.byte(SLOT)==start and not c.byte(0x2a00)
        assert c.byte(TAG)==0xa5 and c.byte(WITNESS)==2 and c.byte(CFG)==c.byte(CTRL)==1
        c.hx(idle,0)
        assert gate.poll(c.get(PAD),8,0) and c.dispatch() is None
        assert known_before(c) and not c.get(PAD2) and not c.get(SOURCE)
        if not idle:
            assert c.get(DIAG)==key and not gate.poll(0,200,0)
        # After the input has cleared, start a full 1..3 -> 4 -> original
        # selection with no physical 2P. No re-selection at a slot 4 start.
        if start!=4:
            pulse(c,images,'switch4',idle)
        pulse(c,images,'save4',idle)
        pulse(c,images,'load4',idle)
        if start!=4:
            pulse(c,images,'switch'+str(start),idle)
        assert c.byte(SLOT)==c.byte(RESIDENT)==start
        count+=1
    # If a different 1P direction was used, the diagnostic word can differ
    # from the selected slot. A residual load byte $55 then stops the host.
    c=Cart(image,5,flag=0x55)
    c.put(SLOT,2,1)
    assert c.frame(0x2800,0) is None and c.frame(0,0) is None
    assert c.byte(SLOT)==2 and c.get(DIAG)==0x2800 and not known_before(c)
    print('PASS actual MCU gate + cold init: %d runs, 2P unconnected ($421A=0000), '
          'and one mismatched 1P diagnostic'%count)


def check_mcu(source,image,images):
    import ctypes
    import subprocess
    import tempfile
    from test_mcu_gate import host,api
    src=(source/'src/savestate.c').read_bytes()
    assert hashlib.sha256(src).hexdigest()=='0ab54e8abfd1fe7ec2b4563feac67319f87b96967e7583458a59938133cea76e', 'use v3.1 LF sources'
    body=src[src.index(b'#define HG_GRACE'):src.index(b'void load_backup_state() {')]
    with tempfile.TemporaryDirectory() as tmp:
        lib=str(Path(tmp)/'gate.so')
        subprocess.run(['cc','-shared','-fPIC','-Wall','-Werror','-O2','-x','c','-','-o',lib],
                       input=host.encode()+body+api.encode(),check=True)
        gate=ctypes.CDLL(lib)
        gate.hook_gate_arm.restype=None
        cold_boot(gate,image,images)
        count=0
        for op,idle,lag in product(PULSE,IDLES,(1,3,7)):
            c=setup(image,1 if op=='switch4' else 4,15,0x55)
            pulse(c,images,op,idle,lag,gate)
            count+=1
    print('PASS actual hook_gate_poll C with 6 fixed clients and menu, %d runs'%count)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('menu',type=Path,help='v0.1.1 patched m3nu.bin')
    parser.add_argument('client_root',type=Path,help='unpacked Savestate2snes Plus31 v0.5.1 folder')
    parser.add_argument('--stock',type=Path,help='also check unmodified v3.1 m3nu.bin profile')
    parser.add_argument('--old',type=Path,help='also exercise the v0.1.0 m3nu.bin')
    parser.add_argument('--mcu-source',type=Path,help='also test the v3.1 MCU gate (source root, Linux cc)')
    parser.add_argument('--quick',action='store_true',help='skip both 65536-word passes and invalid-context matrix')
    args=parser.parse_args()
    image=args.menu.read_bytes()
    print('menu SHA256',hashlib.sha256(image).hexdigest())
    check_profile(image)
    images=read_clients(args.client_root)
    if args.stock:
        stock=args.stock.read_bytes()
        assert hashlib.sha256(stock).hexdigest()==ORIGINAL and not profile(stock)
        print('PASS unmodified v3.1 has no P2SLOT01 marker pair')
    if args.old:
        check_previous(args.old.read_bytes(),images)
    direct_actions(image,images)
    check_routes(image,images)
    check_refusal(image,images)
    if args.mcu_source:
        check_mcu(args.mcu_source,image,images)
    if args.quick:
        print('SKIP exhaustive and invalid-context checks (--quick)')
    else:
        check_filter(image)
    print('Offline only: PC control flow, MCU, temporary RAM and SD effects simulated.')


if __name__=='__main__':
    main()
