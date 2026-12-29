#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Compare the user's DKC physical profile before/after the PC slot change.
No ROM or SD. A sample is a stable pair of joypad words (not wall time).
"""
import sys
from pathlib import Path
from qa_cpu import Cart, ACTIONS, SAVE, LOAD, MENU, PAD, SOURCE, check
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from patch import PATCHED, PREVIOUS, sha

KEYS = {0x0050:'save', 0x0060:'load', **{k:v for k,v in ACTIONS.items() if k & 0x2000}}

def console(image):
    c = Cart(image, 5, dual=True, auto=True)
    # Hook and slots on. Disable FPGA buttons and both copies of the overlay.
    # dispatch() receives no FPGA button command in this scenario.
    for addr in (0xff0112, 0xff023d, 0xff0710):
        c.put(addr, 0, 1)
    c.put(0xfe1002, 0x0050)
    c.put(0xfe1004, 0x0060)
    return c

def sample(image, first, p1, p2):
    c = console(image)
    if not first:
        check(c.frame(0,0) is None, 'idle')
    action = c.frame(p1,p2)
    return (action,c.get(PAD),c.get(SOURCE),c.byte(0x2a00),c.byte(0xfe100f))

def compare(new,old):
    check(sha(new)==PATCHED and sha(old)==PREVIOUS,'need v0.1.1 and v0.1.0 in this order')
    count=0
    for first in (True,False):
        for key,result in KEYS.items():
            for p1,p2,expected in [(key,0,None),(0,key,result),(0x0011,key,result),
                                   (0x30,key,None),(0x20,key,result),(0x10,key,result),
                                   (0x8000,key,result),(0x100,key,result),(0x800,key,result),
                                   (key,key,result)]:
                a=sample(new,first,p1,p2)
                check(a==sample(old,first,p1,p2) and a[0]==expected,
                      f'physical {first=} {p1=:04x} {p2=:04x} {a=} {expected=}')
                count+=1
        for key in (SAVE,LOAD,MENU,0x3030,0x2070):
            for p1,p2 in [(key,0),(0,key)]:
                a=sample(new,first,p1,p2)
                # Physical DKC matches X+R even with extra keys. FPGA commands are off.
                expected='save' if p2==0x2070 else None
                check(a==sample(old,first,p1,p2) and a[0]==expected,'custom shortcut')
                count+=1
    print('PASS old/new DKC physical agreement',count,'pairs incl. stable P1 L+R priority')
    # P1 can release either shoulder before the next stable sample. This is
    # a timing example, not a claim about the exact timing on the user's SNES.
    for image in (new,old):
        c=console(image)
        check(c.frame(0x30,0x60) is None,'both shoulders held')
        check(c.frame(0x20,0x60)=='load','after one shoulder release')
        for p1 in range(0,65536,16):
            c=console(image)
            check(c.frame(p1,0) is None and not c.byte(0x2a00),f'1P fired {p1:04x}')
    print('PASS old/new DKC 1P-only 4096 + 4096 words, and shoulder release sequences')

if __name__=='__main__':
    compare(*(Path(a).read_bytes() for a in sys.argv[1:]))
