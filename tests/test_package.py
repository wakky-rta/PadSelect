#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Test official input, round-trip, layout, local CLI and optional source build."""
import contextlib, io, os, shutil, struct, subprocess, sys, tempfile, zipfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import patch as p

def check(cond,msg):
    if not cond: raise AssertionError(msg)

def reject(fn,*args):
    try:fn(*args)
    except (ValueError,OSError): return
    raise AssertionError('invalid input accepted')

def audit(zpath,src=None):
    stock=p.read_input(zpath)
    patched=p.transform(stock)
    check(p.transform(patched, True)==stock,'reverse mismatch')
    with zipfile.ZipFile(zpath) as z:
        ja=z.read('sd2snes/lang/ja.bin')
        check(z.read('sd2snes/menu.bin')==stock,'unexpected Mk.II file')
    check(p.sha(ja)=='1dd9aa64517e4befb41d8b9e022d92a1d33444ad4fd940b6708544bd8df31de5','ja.bin')
    allowed=set()
    for start,b,a in p.delta():
        allowed.update(range(start,start+len(bytes.fromhex(b))))
    diff={i for i,(x,y) in enumerate(zip(stock,patched)) if x!=y}
    check(len(diff)==459 and diff<=allowed,'unlisted changes')
    check(not p.pc_profile(stock) and p.pc_profile(patched),'wrong external profile')
    check(len(p.delta())==6 and len(bytes.fromhex(p.delta()[-1][2]))==472,'payload size')
    check(patched[0xff00:0x10000]==stock[0xff00:0x10000],'header')
    check(patched[0x20000:]==stock[0x20000:],'extension or original string pool changed')
    check(stock[0x3ff00:0x3ff04]==b'EXT1','extension')
    check(patched[0xa434:0xa438]==bytes.fromhex('04a301ff'),'KV row')
    base=int.from_bytes(patched[0xa431:0xa434],'little')-0xc00000
    check(base==0x1f500 and patched[base+20:base+22]==b'\xff\xff','KV table')
    check(patched[0xa6f4:0xa700]==bytes.fromhex('afa301ff2f1101ff49ff6a6b'),'low bit test')
    for i,(key,en,jp) in enumerate([(0,b'Off',b'OFF'),(1,b'On',b'ON'),(3,b'On: P1',b'ON: 1P'),(5,b'On: P2',b'ON: 2P')]):
        k,t,bank=struct.unpack_from('<HHB',patched,base+i*5)
        check(k==key and k&1==bool(i) and bank==0xc1,'key')
        off=0x10000+t
        text=0x20000+struct.unpack_from('<H',patched,off)[0]
        textja=struct.unpack_from('<H',patched,off+16)[0]-0x2000
        check(patched[text:text+len(en)+1]==en+b'\0','English pointer')
        check(ja[textja:textja+len(jp)+1]==jp+b'\0','Japanese pointer')
    print('PASS official release, byte ranges, reserved header, EXT1, 4 key values, EN/JA pointers')
    win=(root/'source/win/patch_data.h').read_text(encoding='ascii')
    exe=(root/'Plus31-PadSelect.exe').read_bytes()
    reader=(root/'Read-PadSelect.ps1').read_text(encoding='utf-8')
    for start,b,a in p.delta():
        check(('{0x%xu,"%s","%s"}'%(start,b,a)) in win,'C++ delta drift')
        check(a.encode() in exe and b.encode() in exe,'exe data')
        token=(f'{start+0xc00000:X}:'+a.upper()) if len(a)<25 else p.sha(bytes.fromhex(a))
        check(token in reader,'diagnostic drift')
    check(all(v.encode() in exe for v in (p.ORIGINAL,p.PATCHED)), 'exe hash constants')
    check(all(s.encode('utf-16le') in exe for s in ['v0.1.2','0.1.2','v0.1.1','P2SLOT01','試験適用…','復元候補を作成…']), 'resource versions')
    check(exe[:2]==b'MZ' and struct.unpack_from('<H',exe,4+struct.unpack_from('<I',exe,60)[0])[0]==0x8664,'machine')
    print('PASS embedded data agreement for EXE, C++, Python, reader')
    if src:
        built=(src/'snes/menu.bin').read_bytes()
        check(built[:0x30000]==stock[:0x30000],'C0-C2 mismatch')
        check(ja==(src/'snes/lang_ja.bin').read_bytes(),'JA mismatch')
        mismatches=[i for i,(x,y) in enumerate(zip(built,stock)) if x!=y]
        check(len(built)==len(stock) and len(mismatches)==10176 and
              all(0x3ff00<=e<=0x3ff4e or 0x4d600<=e<=0x4fe01 for e in mismatches),'public build mismatch')
        print('PASS C0-C2 rebuild, ja.bin, release-only differences confined to C3/C4')
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        d=Path(tmp)/'日本語 テスト'
        d.mkdir()
        f=d/p.NAME
        f.write_bytes(stock)
        p.execute('check',f)
        reject(p.execute,'restore',f,d)
        check(len(list(d.iterdir()))==1,'diagnosis side effects')
        other=d/'menu.bin'
        other.write_bytes(stock)
        reject(p.read_input,other)
        for bad in (stock[:-1],stock+b'x',bytes([stock[0]^1])+stock[1:]):
            f.write_bytes(bad)
            reject(p.execute,'apply',f,d)
        f.write_bytes(stock)
        tree=p.execute('apply',f,d)
        two=p.execute('apply',zpath,d)
        check(tree!=two and f.read_bytes()==stock,'overwrote file')
        output=tree/'patched'/p.MEMBER
        check(output.read_bytes()==patched and (tree/'original'/p.MEMBER).read_bytes()==stock,'export')
        reject(p.execute,'apply',output,d)
        restored=p.execute('restore',output,d)
        check((restored/'original'/p.MEMBER).read_bytes()==stock,'restore')
        check(output.read_bytes()==patched,'source changed')
        reject(p.write_verified,d,p.NAME,patched)
        check(f.read_bytes()==stock,'overwrite')
        check(not (tree/'INCOMPLETE.txt').exists(), 'unfinished')
        for n in [0xb22b,0x1f516,0x1f51f,0x1f525]:
            b=bytearray(patched)
            b[n]^=0x30
            check(not p.pc_profile(b),'torn profile')
            f.write_bytes(b)
            reject(p.execute,'restore',f,d)
        b=bytearray(patched)
        b[0xb22a:0xb22e]=bytes.fromhex('2216f5c1')
        check(not p.pc_profile(b),'old JSL')
        f.write_bytes(b)
        reject(p.execute,'apply',f,d)
        f.write_bytes(stock)
        def run(script,*args,ok=True):
            result=subprocess.run([sys.executable,'-B',script,*args],capture_output=True,
                                  env=dict(os.environ,PYTHONUTF8='1'))
            check(result.returncode==(0 if ok else 1),repr(result.stderr))
            return result
        script=root/'patch.py'
        check(b'0.1.2' in run(script,'--version').stdout,'cli version')
        check(b'P2SLOT01' in run(script,'check',f).stdout,'cli profile')
        cli=d/'cli'
        cli.mkdir()
        run(script,'apply',zpath,'--out',cli)
        file=next(cli.iterdir())/'patched'/p.MEMBER
        check(file.read_bytes()==patched,'cli bytes')
        run(script,'restore',file,'--out',cli)
        run(script,'apply',file,'--out',cli,ok=False)
        check(len(list(cli.iterdir()))==2,'failed output')
        shutil.copyfile(script,d/'patch.py')
        raw=(root/'delta.json').read_bytes()
        (d/'delta.json').write_bytes(raw+b' ')
        check(b'delta.json' in run(d/'patch.py','apply',f,'--out',cli,ok=False).stderr,'altered delta')
        check(len(list(cli.iterdir()))==2 and f.read_bytes()==stock,'failure modified input or wrote output')
    print('PASS damaged profile, stale JSL, CLI process and metadata tamper checks')
    print('PASS CLI check, apply, restore, ZIP input, bad-size/hash/name, collisions, no overwrite')

if __name__=='__main__':
    audit(*[Path(v) for v in sys.argv[1:]])
