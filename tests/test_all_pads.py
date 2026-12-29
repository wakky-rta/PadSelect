#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""All 4096 first-port standard words vs idle and six standard P2 actions.
Also all P2 words vs idle P1. No physical timing simulated."""
import sys
from pathlib import Path
from qa_cpu import Cart, ACTIONS, MENU, PAD, SOURCE, check
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from patch import PATCHED, sha

commands = {0x3030:0x80,0x2070:0x81,0x10b0:0x82,0x9030:0x83,0x5030:0x84,0x1070:0x85}

def run(image):
    check(sha(image)==PATCHED,'wrong build')
    for mode in (3,5):
        for word in range(0,65536,16):
            c=Cart(image,mode)
            c.hx(word if mode==5 else 0, word if mode==3 else 0)
            action=c.dispatch(commands.get(word,0))
            check(action in (None,'menu') and c.byte(0x2a00)==0,
                  f'forbidden input triggered {action}, mode={mode} pad={word:04x}')
        print(f'PASS mode={mode} blocked shortcuts from other port (4096)',flush=True)
    for key,expected in ACTIONS.items():
        for word in range(0,65536,16):
            c=Cart(image,5)
            c.hx(word,key)
            actual=c.dispatch(commands.get(c.get(PAD),0))
            if word & 0x30 == 0x30:
                ok=actual in (None,'menu') and not c.byte(0x2a00) and not c.get(SOURCE)
            else:
                ok=actual==expected and c.get(SOURCE)==1 and c.get(PAD)==key
            check(ok, f'P1={word:04x} P2={key:04x} result={actual}')
        print(f'PASS P2 {expected} vs 4096 P1 inputs including L+R priority',flush=True)
    # Run the IRQ prechecks too, both on a fresh and initialized image.
    count=0
    for mode in (3,5):
        for pad, expected in ACTIONS.items():
            for init in (False,True):
                for source in (1,2):
                    c=Cart(image,mode)
                    if init:c.frame(0,0)
                    c.put(0x4212,0,1)
                    result=c.frame(pad if source==1 else 0x0200,pad if source==2 else 0)
                    check(result==(expected if mode==source*2+1 else None),f'IRQ {mode} {pad:x} {source} {result}')
                    count+=1
    print(f'PASS mid-frame IRQ ({count})')
if __name__ == '__main__':
    run(Path(sys.argv[1]).read_bytes())
