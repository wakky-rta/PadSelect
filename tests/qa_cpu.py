#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Offline tests of actual menu machine code. Python 3.9+, no external modules.

Models native 65C816 instructions used by the input paths only, with a flat memory
map representing the mapped hook. No device I/O, cycle timing, FPGA command
generation, MCU polling, SD writes, or transfers of the game state. Execution
stops at the entry to save, load or overlay. The slot command is observed in RAM.
"""
import argparse
import hashlib
from pathlib import Path

BASE, LENGTH = 0xC00000, 0x80000
HX_VECTOR, GATE, HANDLER = 0xC0FF06, 0xC0B3A0, 0xC0AF7E
PAD, SOURCE, PAD2 = 0x002BF0, 0xFF07E2, 0xFF07E4
CFG, DUAL, CTRL = 0xFF01A3, 0xFF02D3, 0xFE1012
CUR, INV, SLOT = 0xFE1008, 0xFE1006, 0xFE100F
SAVE, LOAD, MENU = 0x1010, 0x1020, 0x4230
STOP = {0xC0B44B: 'save', 0xC0B79D: 'load', 0xC1CE56: 'menu'}
N, M, X, D, Z, C = 128, 32, 16, 8, 2, 1
ORIGINAL = '5a07494655916c7906f4513d150c70116e001853d273b3a1f61c71f0f3f8c661'


def check(cond, message):
    if not cond:
        raise AssertionError(message)


class CPU:
    def __init__(self, image):
        self.rom, self.ram = image, {}
        self.s, self.p = 0x1f42, 0
        self.a, self.x, self.y = 0, 0x9876, 0x5432
        self.busy = 0
        self.writes = set()

    def byte(self, addr):
        if addr in self.ram:
            return self.ram[addr]
        if BASE <= addr < BASE + LENGTH:
            return self.rom[addr - BASE]
        return 0

    def get(self, addr, n=2):
        if addr == 0x4212 and self.busy:
            self.busy -= 1
            return 0x81 | ((self.byte(0x4213) << 8) if n == 2 else 0)
        if n == 1:
            return self.byte(addr)
        if n == 2:
            return self.byte(addr) | (self.byte(addr + 1) << 8)
        return self.get(addr) | (self.byte(addr + 2) << 16)

    def put(self, addr, v, n=2):
        for i in range(n):
            self.ram[addr+i] = (v >> (8*i)) & 0xff

    def push(self, val, n):
        self.s -= n
        self.put(self.s+1, val, n)

    def pop(self, n):
        v = self.get(self.s+1, n)
        self.s += n
        return v

    def flag(self, mask, val):
        self.p = self.p | mask if val else self.p & ~mask

    def nz(self, v, mask):
        v &= mask
        self.flag(Z, not v)
        self.flag(N, v & ((mask+1) >> 1))
        return v

    def fetch(self, n=1):
        v = self.get(self.pc, n)
        self.pc += n
        return v

    def call(self, addr, a=0, p=0, stop=None):
        """JSL from a synthetic caller in bank 00, or actual JSL at GATE."""
        self.a, self.p = a, p
        old = (self.s, self.x, self.y)
        if addr == GATE:  # execute the actual four bytes from the menu
            self.pc, end = addr, addr+4
        else:
            self.push(0x002a1b, 3)
            self.pc, end = addr, 0x002a1c
        for _ in range(2500):
            if self.pc == end:
                check((self.s, self.x, self.y) == old,
                      f'${addr:06x}: S/X/Y not preserved')
                return None
            if stop and self.pc in stop:
                check((self.s, self.x, self.y) == (old[0]-6, *old[1:]),
                      f'${addr:06x}: stack or index damage on dispatch')
                return stop[self.pc]
            self.step()
        raise AssertionError(f'no return from ${addr:06x}, PC=${self.pc:06x}')

    def step(self):
        pc = self.pc
        op = self.fetch()
        n, mask = (1, 255) if self.p & M else (2, 65535)
        a = self.a & mask
        if op in (0x80, 0x90, 0xb0, 0xf0, 0xd0, 0x10, 0x30):
            flag = {0x90:C, 0xb0:C, 0xf0:Z, 0xd0:Z, 0x10:N, 0x30:N, 0x80:0}[op]
            d = self.fetch()
            if bool(self.p & flag) == (op in (0xb0, 0xf0, 0x30)):
                self.pc += d-256 if d >= 128 else d
        elif op in (0x20, 0x22, 0x4c, 0x5c):
            size = 3 if op in (0x22, 0x5c) else 2
            dest = self.fetch(size)
            if size == 2:
                dest |= pc & 0xff0000
            if op in (0x20, 0x22):
                self.push(self.pc-1, size)
            self.pc = dest
        elif op == 0x60:
            self.pc = (pc & 0xff0000) | ((self.pop(2)+1) & 65535)
        elif op == 0x6b:
            self.pc = self.pop(3)+1
        elif op in (0xc2, 0xe2):
            self.flag(self.fetch(), op == 0xe2)
            if self.p & X:
                self.x &= 0xff
                self.y &= 0xff
        elif op in (0x18, 0x38, 0xd8):
            self.flag(D if op == 0xd8 else C, op == 0x38)
        elif op == 0x08:
            self.push(self.p, 1)
        elif op == 0x28:
            self.p = self.pop(1)
        elif op == 0xf4:
            self.push(self.fetch(2), 2)
        elif op == 0x48:
            self.push(a, n)
        elif op in (0xda, 0x5a, 0xfa, 0x7a, 0xaa, 0xa2, 0xca):
            check(not self.p & X, 'unexpected 8-bit index access')
            if op == 0xda:
                self.push(self.x, 2)
            elif op == 0x5a:
                self.push(self.y, 2)
            elif op == 0x7a:
                self.y = self.nz(self.pop(2), 65535)
            elif op == 0xfa:
                self.x = self.nz(self.pop(2), 65535)
            elif op == 0xaa:
                self.x = self.nz(self.a, 65535)
            elif op == 0xa2:
                self.x = self.nz(self.fetch(2), 65535)
            else:
                self.x = self.nz(self.x-1, 65535)
        elif op in (0x8f, 0x83):
            addr = self.fetch(3) if op == 0x8f else self.s+self.fetch()
            self.writes.update(range(addr, addr+n))
            self.put(addr, a, n)
        elif op == 0xea:
            pass
        else:
            if op in (0xa9, 0x89, 0x29, 0x49, 0x09, 0xc9):
                b = self.fetch(n)
            elif op in (0xaf, 0x2f, 0x4f, 0x0f, 0xcf, 0xef):
                b = self.get(self.fetch(3), n)
            elif op in (0xa3, 0x23, 0xc3):
                b = self.get(self.s+self.fetch(), n)
            elif op in (0x68, 0x3a, 0x1a, 0x4a, 0x0a, 0x8a):
                b = 0
            else:
                raise AssertionError(f'unsupported opcode ${op:02x} at ${pc:06x}')
            if op in (0xc9, 0xcf, 0xc3):
                self.flag(C, a >= b)
                self.nz(a-b, mask)
                return
            if op == 0x89:
                self.flag(Z, not a & b)
                return
            if op in (0x29, 0x2f, 0x23):
                b &= a
            elif op in (0x09, 0x0f):
                b |= a
            elif op in (0x49, 0x4f):
                b ^= a
            elif op == 0x4a:
                self.flag(C, a & 1)
                b = a >> 1
            elif op == 0x0a:
                b = a << 1
                self.flag(C, b > mask)
            elif op == 0x3a:
                b = a-1
            elif op == 0x1a:
                b = a+1
            elif op == 0x68:
                b = self.pop(n)
            elif op == 0x8a:
                b = self.x
            elif op == 0xef:
                check(not self.p & D, 'decimal SBC not modeled')
                b = a-b-int(not self.p & C)
                self.flag(C, b >= 0)
            self.a = (self.a & ~mask) | self.nz(b, mask)


class Cart(CPU):
    """Initialize the live mirror exactly at the boundary of game execution."""
    def __init__(self, image, mode, dual=True, auto=True, flag=0x55):
        super().__init__(image)
        self.mode, self.dual = mode, dual
        for addr, val in {
            CFG:mode, CFG+1:0x1e, CFG+2:1, CTRL:mode, CTRL+1:flag,
            DUAL:int(dual), DUAL+1:1, 0xff0111:1, 0xff0112:1, 0xff023d:1,
            0xff0710:1, 0xf90700:0x80|int(auto), 0x4212:0x80, 0x4213:0x7f,
            SLOT:4, 0xff0716:8, 0xff071b:4
        }.items():
            self.put(addr, val, 1)
        for addr, val in {
            0xff0704:MENU, 0xff0706:MENU^65535, 0xfe1002:SAVE, 0xfe1004:LOAD,
            0xfe1010:0x2000, 0xfe1000:0x0101
        }.items():
            self.put(addr, val)

    def hx(self, p1, p2, busy=0, x8=False):
        self.busy = busy
        self.put(0x4218, p1)
        self.put(0x421a, p2)
        if self.dual or (p1 & 15) == 4:
            if x8:
                self.x &= 255
                self.y &= 255
            self.call(self.get(HX_VECTOR, 3), a=p1, p=X if x8 else 0)
            check(bool(self.p & X) == x8, 'hx changed index width')
        else:
            self.put(PAD, p1)
        check(self.get(SOURCE) in (0, 1), 'unexpected source')
        check(self.get(0x4218) == p1 and self.get(0x421a) == p2,
              'game input changed')
        if not self.byte(0xf90700) & 1:
            # The original NMI manual-read path overwrites PAD from port 1.
            self.put(PAD, p1)

    def allowed(self):
        v = self.get(PAD)
        self.put(CUR, v)
        self.put(INV, v ^ 65535)
        self.call(GATE, a=0xd700, p=M)
        check(self.p & M and not self.p & X, 'gate width changed')
        return not bool(self.p & Z)

    def dispatch(self, command=0):
        self.put(0x2bf2, command, 1)
        self.put(0x2a00, 0, 1)
        r = self.call(HANDLER, p=M, stop=STOP)
        check(not self.writes.intersection({CFG+1, CFG+2, CTRL+1, DUAL,
                                             0x4218, 0x4219, 0x421a, 0x421b}),
              'unexpected write to adjacent config, flag or live input')
        if self.byte(0x2a00):
            check(self.byte(0x2a00) == 0x41, 'unexpected MCU command')
            slot = self.byte(0x2a04)
            check(self.byte(SLOT) == (slot | 0x80), 'slot not marked pending')
            return 'slot' + str(slot)
        return r

    def frame(self, p1, p2, **kw):
        self.hx(p1, p2, **kw)
        return self.dispatch()


ACTIONS = {SAVE:'save', LOAD:'load', 0x2800:'slot1', 0x2100:'slot2',
           0x2400:'slot3', 0x2200:'slot4'}


def legacy(p1, p2, dual):
    """Port arbitration in v3.1 hookxlate.a65 (settled samples)."""
    if not p1 & 11:
        p1 &= 0xfff0
    if dual and not p2 & 11 and p2 & 0xfff0:
        if p1 & 15 or not p1 or (p1 & 48 != 48 and p2 & 48 == 48):
            return 1, p2 & 0xfff0
    return 0, p1


def run_tests(image, stock):
    count = 0
    modes = (0, 1) if stock else (0, 1, 3, 5)
    for mode in (0, 1):
        for dual in (False, True):
            for p1 in (0, 4, 1, 0x11, 0x202, 0x4000, 48, MENU, SAVE, LOAD, 0x2200):
                for p2 in (0, 4, 1, 0x108, 0x100, 48, MENU, SAVE, LOAD, 0x2204):
                    cart = Cart(image, mode, dual)
                    cart.hx(p1, p2)
                    got = cart.get(SOURCE), cart.get(PAD)
                    check(got == legacy(p1, p2, dual),
                          f'legacy arbitration {mode=} {dual=} {p1=:04x} {p2=:04x} {got=}')
                    count += 1
    print(f'PASS legacy arbitration ({count})')

    count = 0
    for mode in modes:
        for dual in (False, True):
            for val, label in ACTIONS.items():
                for side in (0,1):
                    cart = Cart(image, mode, dual)
                    expected = (mode in (1,3) if side == 0 else dual and mode in (1,5))
                    actual = cart.frame(0 if side else val, val if side else 0)
                    check(actual == (label if expected else None),
                          f'action {mode=} {dual=} P{side+1} {label=} {actual=}')
                    count += 1
            for p1, p2 in ((MENU, 0), (0, MENU), (MENU, SAVE)):
                actual = Cart(image, mode, dual).frame(p1, p2)
                check(actual == ('menu' if p1 or dual else None),
                      f'menu {mode=} {dual=} {p1=:04x} {p2=:04x} {actual=}')
                count += 1
            for side in (0,1):
                cart = Cart(image, mode, dual)
                cart.hx(0 if side else 0x3030, 0x3030 if side else 0)
                check(cart.dispatch(command=0x81) is None, 'firmware-command veto failed')
                count += 1
            for p1,p2 in ((0x1000, 0x10), (0x20,0x1000), (0x2000,0x200), (0x200,0x2000)):
                check(Cart(image,mode,dual).frame(p1,p2) is None,
                      f'composite gesture generated {mode=} {dual=} {p1=} {p2=}')
                count += 1
    print(f'PASS single-port dispatch, menu, command veto, no OR mixing ({count})')
    if stock:
        return

    count = 0
    for mode in modes:
        for dual in (False, True):
            for flag in (0, 1, 0x55, 0xff):
                for side in (0, 1):
                    cart = Cart(image, mode, dual, flag=flag)
                    check(cart.frame(0, 0) is None, 'false neutral activation')
                    normalized = mode == 5 and dual
                    result = 1 if normalized else mode
                    check(cart.byte(CFG) == cart.byte(CTRL) == result and
                          cart.byte(CTRL+1) == flag and cart.byte(CFG+1) == 0x1e and
                          cart.byte(0xff01b8) == (0xa5 if normalized else 0),
                          f'initialization {mode=} {dual=} {flag=}')
                    cart.hx(0 if side else SAVE, SAVE if side else 0, x8=True)
                    source = cart.get(SOURCE)
                    expected = mode == 1 or mode == 3 and not source or normalized and source == 1
                    check(cart.allowed() == expected, f'gate {mode=} {dual=} {source=}')
                    count += 1
    print(f'PASS init, adjacent bytes, gate Z flag ({count})')

    count = 0
    for val, label in ACTIONS.items():
        for init in (False, True):
            for p1 in (0, 1, 0x0011, 0x0021, 0x0100, 0x0200, 0x0400, 0x0800,
                       0x8000, 0x9000, 0x0040, 0x4010, 0x0204, SAVE, LOAD, 0x2200):
                for wait in (0, 2):
                    cart = Cart(image, 5)
                    if init:
                        check(cart.frame(0, 0) is None, 'false activation')
                    actual = cart.frame(p1, val, busy=wait)
                    check(actual == label and cart.get(SOURCE) == 1 and cart.get(PAD) == val,
                          f'P2 busy P1 {p1=:04x} {val=:04x} {init=} {wait=} {actual=}')
                    count += 1
            for p1,p2 in ((val,0), (val,0x4000), (val,0x0001), (0,val|1), (0,val|2)):
                cart = Cart(image,5)
                if init:
                    cart.frame(0,0)
                check(cart.frame(p1,p2) is None, f'P2 guard {p1=:04x} {p2=:04x} {init=}')
                count += 1
            for mode,p1,p2,expected in (
                (3,val,0x0100,label), (3,val|4,0,label), (3,val|1,0,None),
                (3,0,val,None), (5,1,val|4,label), (5,MENU,val,'menu'),
                (5,0x30,val,None)):
                cart = Cart(image, mode)
                if init:
                    cart.frame(0,0)
                actual = cart.frame(p1,p2)
                check(actual == expected, f'source {mode=} {p1=:04x} {p2=:04x} {actual=} {expected=}')
                count += 1
            for p1,p2 in ((val,0), (0,val), (val,val), (val,MENU)):
                for shadow in (0,0x80):
                    cart = Cart(image, 5, auto=False)
                    cart.put(0xF90700,shadow,1)
                    if init:
                        cart.frame(0,0)
                    check(cart.frame(p1,p2) is None, f'manual port read {p1=:04x} {p2=:04x}')
                    count += 1
    print(f'PASS simultaneous input, ID nibble, manual read, pre/post init ({count})')

    count = 0
    for init in (False,True):
        for p1 in (0x0100, 0x0011):
            for val, label in ((0x0050,'save'), (0x0060,'load'), (0x4200,'slot4'),
                               (SAVE,None), (LOAD,None), (0x2200,None)):
                cart = Cart(image,5)
                cart.put(0xFE1002,0x0050)
                cart.put(0xFE1004,0x0060)
                cart.put(0xFE1010,0x4000)
                if init:
                    cart.frame(0,0)
                actual = cart.frame(p1,val)
                check(actual == label, f'remapped buttons {val=:04x} {label=} {actual=}')
                count += 1
        cart = Cart(image,5)
        cart.put(0xFF0704,0x4180)
        cart.put(0xFF0706,0x4180 ^ 65535)
        if init:
            cart.frame(0,0)
        check(cart.frame(0x4180,SAVE) == 'menu', 'custom P1 menu lost priority')
        count += 1
        for stale in ACTIONS:
            cart = Cart(image,5)
            if init:
                cart.frame(0,0)
            cart.put(PAD2,stale)
            cart.hx(0x0100,stale,busy=100)
            check(cart.busy > 0 and cart.get(SOURCE)==0 and
                  cart.get(PAD)==0x0100 and cart.dispatch() is None,
                  'P2 timeout while P1 holds right')
            count += 1
            for mode in (1,5):
                cart = Cart(image,mode)
                if init:
                    cart.frame(0,0)
                cart.put(PAD2,stale)
                cart.hx(0,0,busy=100)
                check(cart.get(SOURCE) == (mode == 1), 'P2 sample after timeout')
                if mode == 5:
                    check(cart.dispatch() is None, 'stale P2 gesture accepted')
                count += 1
    print(f'PASS custom inputs, menu priority, exhausted fill wait ({count})')

    count = 0
    for mode in (0,1,3,5):
        for dual in (False,True):
            for val in (SAVE, LOAD, 0x2200):
                cart = Cart(image,mode,dual)
                cart.put(CTRL,0,1)  # effective overlay-only mode
                check(cart.frame(val, val) is None and cart.byte(CTRL) == 0,
                      'disabled handler re-enabled')
                count += 1
    for mode in (2,4,6,0xff):
        for val in (SAVE,LOAD,0x2200):
            for side in (0,1):
                cart = Cart(image,mode)
                check(cart.frame(0 if side else val, val if side else 0) is None,
                      'unknown mode allowed')
                count += 1
    for val in (SAVE,LOAD,0x2200):
        for addr, value in ((SOURCE,0),(SOURCE,2),(PAD2,val^0x4000),
                            (PAD2,val|1),(DUAL,0),(0xff01b8,0x88),(CFG,3),(CTRL,3)):
            cart = Cart(image,5)
            cart.frame(0,0)
            cart.hx(0,val)
            cart.put(addr,value,2 if addr in (PAD2,SOURCE) else 1)
            check(not cart.allowed(), f'inconsistent control block accepted {addr=:06x}')
            count += 1
    print(f'PASS inactive states, unknown modes, inconsistent source/config ({count})')


def test_v71(image, source, stock):
    count = 0
    for action, mask, digest in (
        ('save',SAVE,'3cf8956a3b0c97cd5bff153e2a7eff5d23bf886853adbe0cadb16f9b9691a0d3'),
        ('load',LOAD,'843c8afef667ce74aca9024f1e7872206d2492021b11d92f53a7d0b37bb356e4')):
        blob = (source / (action+'4.inc')).read_text(encoding='ascii')
        code = bytes.fromhex(blob.replace('"', ''))
        check(len(code)==320 and hashlib.sha256(code).hexdigest()==digest,
              'need the original v7.1 source/*.inc')
        for mode in ((1,) if stock else (1, 5)):
            for flag in ((0,1,0x55) if action == 'save' else (0,)):
                for idle in (0,1,0x11,0x21):
                    cart = Cart(image,mode,flag=flag)
                    cart.frame(0,0)
                    check(cart.byte(CFG)==cart.byte(CTRL)==cart.byte(DUAL)==1,
                          'v7.1 control byte mismatch')
                    for i,b in enumerate(code):
                        cart.put(0xdf0100+i,b,1)
                    for addr,v in ((0xdf024a,8),(0xdf024c,4),(0xdf024e,flag*256+1)):
                        cart.put(addr,v)
                    cart.put(0xdf0040,1,1)
                    samples = []
                    for tick in range(1,9):
                        cart.hx(idle,0)
                        cart.put(0xf90440,tick)
                        cart.call(0xdf0100,a=0xcafe,p=M)
                        check(cart.a == 0xcafe and cart.p == M, 'v7.1 registers not restored')
                        samples.append(cart.get(PAD))
                        actual = cart.dispatch()
                        if not cart.byte(0xdf0040):
                            break
                        check(actual is None, 'early action on v7.1 warmup')
                    check(samples == [1,1,0,mask] and actual == action and
                          cart.get(0xdf0242)==1 and cart.get(0xdf0240)==1 and
                          not cart.byte(0xdf0040) and cart.get(SOURCE)==1,
                          f'v7.1 {mode=} {action=} {flag=} {idle=} {samples=} {actual=}')
                    count += 1
    print(f'PASS v7.1 original callbacks through menu dispatch ({count})')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('menu', type=Path)
    ap.add_argument('--v71-source', type=Path, help='directory with save4.inc, load4.inc')
    ap.add_argument('--stock', action='store_true', help='baseline on official v3.1')
    args = ap.parse_args()
    image = args.menu.read_bytes()
    check(len(image) == LENGTH, 'incorrect menu size')
    sha = hashlib.sha256(image).hexdigest()
    print('Menu SHA-256',sha)
    if args.stock:
        check(sha == ORIGINAL, '--stock requires unmodified v3.1')
    else:
        check(image[GATE-BASE]==0x22, 'expected a JSL at $C0B3A0')
    run_tests(image,args.stock)
    if args.v71_source:
        test_v71(image,args.v71_source,args.stock)
    else:
        print('SKIP v7.1 callbacks (supply --v71-source)')
    print('PASS offline CPU subset. Hardware timing and actual save/load not tested.')


if __name__ == '__main__':
    main()
