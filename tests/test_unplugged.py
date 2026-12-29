#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Boot through slot return without a physical second controller.
Actual MCU polling C and six 65C816 clients. Synthetic timing, registers,
save/load completion and I/O. No ROM, SD, USB, or real device access.
"""
import sys, tempfile
from test_p2slot01 import *
from test_mcu_gate import host,api
import ctypes
import subprocess

if len(sys.argv)!=4 or not __debug__:
    sys.exit('python3 test_unplugged.py modified/m3nu.bin client_root sd2snes-3.1')
menu,client,mcu=map(Path,sys.argv[1:])
src=(mcu/'src/savestate.c').read_bytes()
assert hashlib.sha256(src).hexdigest()=='0ab54e8abfd1fe7ec2b4563feac67319f87b96967e7583458a59938133cea76e'
body=src[src.index(b'#define HG_GRACE'):src.index(b'void load_backup_state() {')]
temp=tempfile.TemporaryDirectory()
lib=str(Path(temp.name)/'gate.so')
subprocess.run(['cc','-shared','-fPIC','-Wall','-Werror','-O2','-x','c','-','-o',lib],
               input=host.encode()+body+api.encode(),check=True)
gate=ctypes.CDLL(lib)
gate.hook_gate_arm.restype=None
im=menu.read_bytes()
imgs=read_clients(client)
assert profile(im)
print('menu',hashlib.sha256(im).hexdigest())
frames=touches=commands=routes=0
for start,idle,flag,delay,act,twice in product(range(1,5),IDLES,FLAGS,(2,75,250),('F5','F7','F9'),(0,1)):
    c=Cart(im,5,flag=flag)
    c.put(SLOT,start,1)
    c.put(MASK,15,1)
    c.put(RESIDENT,start,1)
    c.put(SEL+1,0x5a,1)
    c.put(NMI,0xfff5)
    gate.hook_gate_arm(1,1)
    t=0
    def step(value,elapsed=2):
        global t,frames,touches
        t+=elapsed
        frames+=1
        touches+=1+twice
        if c.byte(SEL):
            assert value==idle
            run_client(c,idle)
        else:
            c.hx(value,0)
            c.put(NMI,(c.get(NMI)+1)&0xffff)
        assert not c.get(PAD2)
        active=gate.poll(c.get(PAD),t,0)
        if twice:
            active=gate.poll(c.get(PAD),t,0)
        if active:
            s=c.s
            ret=c.dispatch()
            c.s=s
            return ret
    assert not step(0) and not step(0) and not known_before(c)
    key=idle or PULSE['switch'+str(start)]
    assert not step(key) and not step(key) and not step(idle)
    assert known_before(c) and c.byte(SLOT)==start and not c.byte(0x2a00)
    assert c.byte(TAG)==0xa5 and c.byte(CTRL)==c.byte(CFG)==1 and c.byte(WITNESS)==2
    cmds=[] if start==4 else ['switch4']
    if act=='F9':
        cmds+=['save4']
    elif act=='F5':
        cmds+=['load4']
    if start!=4:
        cmds+=['switch'+str(start)]
    for op in cmds:
        assert not step(idle,delay) and not step(idle)
        assert known_before(c) and not c.get(SOURCE) and not c.get(PAD2)
        saved=read_area(c)
        write_area(c,pack_client(c,imgs[op]))
        c.put(SEL,1,1)
        seq=[]
        for k in range(12):
            result=step(idle)
            seq.append(c.get(PAD))
            if c.byte(SEL):
                assert not result
                continue
            assert c.get(PHASE)==2 and c.get(RESULT)==c.get(COUNT)==1
            assert result==NAME[PULSE[op]],(op,result,seq,idle,start,delay,twice)
            break
        assert not c.byte(SEL) and seq==[1,1,0,PULSE[op]]
        commands+=1
        if op.startswith('switch'):
            slot=int(op[-1])
            assert c.byte(SLOT)==(128|slot) and c.byte(0x2a00)==0x41 and c.byte(0x2a04)==slot
            c.put(SLOT,slot,1)
            c.put(RESIDENT,slot,1)
        else:
            assert c.byte(SLOT)==4
            c.put(CTRL+1,int(op=='load4'),1)
        assert not step(idle) and not step(idle)
        assert c.get(DIAG)==PULSE[op] and c.get(CUR)==idle and known_before(c)
        write_area(c,saved)
        assert read_area(c)==saved
    assert c.byte(SLOT)==c.byte(RESIDENT)==start
    routes+=1
print('PASS continuous MCU and client operation',routes,commands,frames,touches)
assert routes==864 and commands==1872
temp.cleanup()
