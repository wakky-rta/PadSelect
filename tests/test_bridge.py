#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""PadSelect + Savestate2snes Plus31 v0.5.1 loopback integration.

Requires Python 3.10+, websockets==16.0, the separate v0.5.1 source archive
and its directprobe test executable. Use a trusted build of that probe only.
Example with Linux, C++17, pkg-config and Qt5 development files (Core, Network,
WebSockets). Run from the PadSelect kit root, adjusting the paths as needed.

    Q=/path/to/Savestate2snes-Plus31-v0.5.1/source/Plus31
    g++ -std=c++17 -O1 -fPIC -DPLUS31 -I"$Q/plus31" -I"$Q" \
        "$Q/tests/directprobe.cpp" "$Q/plus31/bridge.cpp" \
        $(pkg-config --cflags --libs Qt5Core Qt5Network Qt5WebSockets) -o directprobe
    python3 -B tests/test_bridge.py /path/v011/m3nu.bin "$Q" ./directprobe \
        --old /path/v010/m3nu.bin

The CLI uses the real bridge. Its server is direct04.py on 127.0.0.1 at an
ephemeral port. The server runs the submitted fixed client images. Verify
its accepted samples against actual menu instructions via qa_cpu, stopping
at save/load entry or slot command. Simulated USB protocol, MCU, game, SD,
timing and 320 KiB payloads. No real state files, console or GUI required.
"""
import argparse
import asyncio
import hashlib
import sys
from pathlib import Path

import test_p2slot01 as offline


def companion(root):
    for folder in ('source/Plus31', 'Plus31', '.'):
        source=root/folder
        if (source/'tests/direct04.py').is_file():
            break
    else:
        raise SystemExit('Expected the extracted Plus31 v0.5.1 source folder')
    # Import only the tested fixture modules from the external client tree.
    for name,digest in (
        ('tests/direct04.py','525ffa7af40beed5f0f4da40a0541d4d3c7ff26770e747fe756eb4f5f4fe8302'),
        ('plus31/cpu/cpu04.py','f649b4cc204de7eaf66e2aef84000ae12b0c51b2c4512c6406a61615eabd81f9')
    ):
        data=(source/name).read_bytes().replace(b'\r\n',b'\n')
        assert hashlib.sha256(data).hexdigest()==digest, 'Need v0.5.1 '+name
    sys.path.insert(0,str(source/'tests'))
    import direct04
    assert Path(direct04.cpu.__file__).resolve()==(source/'plus31/cpu/cpu04.py').resolve()
    for name,code in offline.read_clients(source).items():
        assert direct04.cpu.ROMS[name]==code
    return direct04


def add_cases(d):
    # All added cases start at 1, save/load and switch/return both on port 2.
    # direct04.py uses flag 0 for pull. The diagnostic pair tests require $55.
    cases=[name for name in d.CASES if name.startswith(('slots-','mode2-'))]
    assert len(cases)==79
    for fault in ('dkc','buttons','menu','bad-pad2','ntt-pad2','busy-pad1',
                  'coldboot','mismatch','ready','mouse1','mouse11','mouse21'):
        actions=('make','push') if fault in ('mismatch','ready') else ('make','push','pull')
        for action in actions:
            name='local-'+fault+'-'+action
            cases.append(name)
            config=('22',1,action,'mode2-slots-test-'+fault,1)
            d.PORT_TESTS[name]=config
            expected=d.PORT_OK if fault=='ready' or fault.startswith('mouse') else d.PORT_BLOCK
            expected[name]=config
    assert len(cases)==113
    d.CASES=tuple(cases)


def run(d,menu,old,probe):
    sig=menu[offline.SIG:offline.SIG+16]
    call=menu[offline.INIT:offline.INIT+4]
    assert sig==d.SLOT_TABLE and call==d.SLOT_CALL
    # The companion derives its negative cases by modifying these two fields.
    d.SLOT_TABLE,d.SLOT_CALL=sig,call
    samples=actions=0

    class MenuDevice(d.DirectDevice):
        def set_case(self,case):
            self.cart=None
            image=old if case=='mode2' else menu if case.startswith('mode2-slots') else None
            if image:
                self.mem[0xc00000:0xc80000]=image
                self.cmd[0x2a18:0x2a1c]=b'\x22'+image[0xff06:0xff09]
                self.cart=offline.fresh(image,self.mem[d.CS+19])
                self.mem[offline.WITNESS]=self.cart.byte(offline.WITNESS)
            # Standard pad on 1P, port 2 empty. Retain the test's injected
            # faults. The original companion uses mouse idle as its default.
            self.idle_pad=0
            d.u16(self.cmd,d.PAD,0)
            d.u16(self.mem,d.CS+8,0)
            super().set_case(case)
            if case=='mode2' and old:
                self.mem[d.SLOT_SIG:d.SLOT_SIG+16]=old[offline.SIG:offline.SIG+16]
                self.mem[d.SLOT_INIT:d.SLOT_INIT+4]=old[offline.INIT:offline.INIT+4]
            if case.startswith('mode2-slots-test-'):
                self.configure(case.removeprefix('mode2-slots-test-'))

        def configure(self,fault):
            m=self.mem
            if fault=='dkc':
                d.u16(m,d.CS+2,0x0050)
                d.u16(m,d.CS+4,0x0060)
            elif fault=='buttons':
                m[d.CFG+18]=0
            elif fault=='menu':
                m[d.G]=m[d.CFG+0x13d]=0
            elif fault in ('bad-pad2','ntt-pad2'):
                d.u16(m,d.SRC+2,0xffff if fault=='bad-pad2' else 4)
            elif fault=='busy-pad1':
                d.u16(self.cmd,d.PAD,0x100)
            elif fault=='coldboot':
                m[d.CS+18]=m[d.CFG+0xa3]=5
                m[d.TAG]=m[offline.WITNESS]=0
                d.u16(m,d.CS,0x0101)
            elif fault in ('mismatch','ready'):
                d.u16(m,d.DIAG+2,0x2200 if fault=='mismatch' else 0x2800)
            elif fault.startswith('mouse'):
                self.idle_pad=int(fault[5:],16)
                d.u16(self.cmd,d.PAD,self.idle_pad)
                d.u16(m,d.CS+8,self.idle_pad)
            else:
                raise ValueError(fault)

        def step(self,age):
            nonlocal samples,actions
            c=self.cart
            if c:
                n=len(self.accepted)
                # Snapshot the context BEFORE this callback changes the mock.
                for addr,size in ((d.CS,20),(d.DIAG,4),(d.G,16),(d.AJR,1),
                                  (offline.CFG,1),(offline.TAG,1),(offline.DUAL,1)):
                    for i in range(size):
                        c.put(addr+i,self.mem[addr+i],1)
            super().step(age)
            if c and len(self.accepted)!=n:
                assert len(self.accepted)==n+1
                word=self.accepted[-1]
                assert self.mem[d.SRC:d.SRC+4]==bytes([1,0,0,0])
                c.hx(self.idle_pad,0)
                assert c.get(offline.PAD2)==0 and not c.get(offline.SOURCE)
                offline.ext(c,word)
                stack=c.s
                result=c.dispatch()
                c.s=stack
                assert result==offline.NAME.get(word),(word,result)
                assert self.mem[d.CS+15]==c.byte(offline.SLOT) and c.get(offline.CUR)==word
                if result:
                    assert c.get(offline.DIAG)==word
                    actions+=1
                samples+=1

    d.DirectDevice=MenuDevice
    add_cases(d)
    sys.argv=[d.__file__,str(probe)]
    asyncio.run(d.main())
    assert (samples,actions)==((351,117) if old else (345,115))
    print('PASS menu comparisons: %d accepted samples incl. %d actions'%(samples,actions))


def main():
    ap=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('menu',type=Path,help='v0.1.1 patched m3nu.bin')
    ap.add_argument('client_root',type=Path,help='extracted Plus31 v0.5.1 folder or source/Plus31')
    ap.add_argument('probe',type=Path,help='local directprobe test executable')
    ap.add_argument('--old',type=Path,help='use actual v0.1.0 menu for the old A5 fixture')
    args=ap.parse_args()
    menu=args.menu.read_bytes()
    assert offline.profile(menu), 'P2SLOT01 menu required'
    print('Menu SHA256',hashlib.sha256(menu).hexdigest())
    old=args.old.read_bytes() if args.old else None
    if old is not None:
        assert hashlib.sha256(old).hexdigest()==offline.OLD_SHA
    else:
        print('Old A5 compatibility uses the companion fixture only (supply --old for menu validation).')
    run(companion(args.client_root.resolve()),menu,old,args.probe.resolve(strict=True))


if __name__=='__main__':
    main()
