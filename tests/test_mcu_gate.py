#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Bridge actual hx_pad instructions to the v3.1 MCU gate C, on Linux."""
from pathlib import Path
import hashlib, subprocess, sys, tempfile, ctypes
from qa_cpu import Cart, PAD, ACTIONS, MENU, SAVE, check

host=r'''
#include <stdint.h>
#include <assert.h>
typedef uint32_t tick_t;
#define SS_SAVE_INPUT_ADDR 0xfe1002
#define SS_LOAD_INPUT_ADDR 0xfe1004
#define SS_STATE_ADDR 0xfe100c
#define SS_SLOTS_INPUT_ADDR 0xfe1010
#define SNESCMD_NMI_PAD 0x2bf0
static unsigned pad, now, hw_gate, state;
static struct { unsigned enable_cheat_overlay, ingame_buttons_menu, enable_savestate_slots; } CFG={1,0x4230,1};
static unsigned sram_readshort(unsigned addr){
    switch(addr){
    case SS_SAVE_INPUT_ADDR:return 0x1010;
    case SS_LOAD_INPUT_ADDR:return 0x1020;
    case SS_SLOTS_INPUT_ADDR:return 0x2000;
    default:assert(0);
    }
}
static void fpga_write_cheat(unsigned id,unsigned val){
    assert(id==7 && (val==0x40 || val==0x4000));
    hw_gate=(val==0x40);
}
static unsigned snescmd_readshort(unsigned addr){assert(addr==SNESCMD_NMI_PAD);return pad;}
static unsigned sram_readbyte(unsigned addr){assert(addr==SS_STATE_ADDR);return state;}
static tick_t getticks(void){return now;}
'''
api=r'''
int poll(unsigned value,unsigned tick,unsigned in_flight){
    now=tick;pad=value;state=in_flight;hook_gate_poll();return hw_gate;
}
'''

def run(gate, image):
    count=0
    for initial in (0,1):
        for value,expected in list(ACTIONS.items())+[(MENU,'menu')]:
            for port1 in (0x100,0x200,0x400,0x800,0x9000,0x0011):
                c=Cart(image,5)
                if initial:c.frame(0,0)
                gate.hook_gate_arm(1,1)
                c.hx(port1,value)
                check(gate.poll(c.get(PAD),0,0)==0,'first sample')
                c.hx(0x8000 if port1!=0x8000 else 0x100,value)
                check(gate.poll(c.get(PAD),1,0)==1,'second sample')
                check(c.dispatch()==expected,'wrong dispatch')
                check(gate.poll(0,2,0)==1,'grace')
                check(gate.poll(0,105,1)==1,'in flight')
                check(gate.poll(0,206,0)==0,'release')
                count+=1
    for v in ACTIONS:
        c=Cart(image,5)
        gate.hook_gate_arm(1,1)
        c.hx(v,0)
        check(gate.poll(c.get(PAD),0,0)==0 and gate.poll(c.get(PAD),1,0)==1,'P1 opens gate')
        check(c.dispatch() is None and not c.byte(0x2a00),'P1 triggered action')
        count+=1
    for port1 in (0,0x0011,0x100,0x200,0x400,0x800):
        c=Cart(image,1)
        gate.hook_gate_arm(1,1)
        c.hx(port1,SAVE)
        gate.poll(c.get(PAD),0,0)
        check(gate.poll(c.get(PAD),1,0)==int(port1 in (0,0x11)),'legacy changed')
        count+=1
    print('PASS actual hook_gate_poll C plus menu instructions',count)

if __name__=='__main__':
    src=(Path(sys.argv[2])/'src/savestate.c').read_bytes()
    check(hashlib.sha256(src).hexdigest()=='0ab54e8abfd1fe7ec2b4563feac67319f87b96967e7583458a59938133cea76e','use v3.1 LF sources')
    body=src[src.index(b'#define HG_GRACE'):src.index(b'void load_backup_state() {')]
    with tempfile.TemporaryDirectory() as tmp:
        lib=str(Path(tmp)/'gate.so')
        subprocess.run(['cc','-shared','-fPIC','-Wall','-Werror','-O2','-x','c','-','-o',lib],input=host.encode()+body+api.encode(),check=True)
        gate=ctypes.CDLL(lib)
        gate.hook_gate_arm.restype=None
        run(gate,Path(sys.argv[1]).read_bytes())
