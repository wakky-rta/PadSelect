#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Run with the official m3nu.bin or v3.1 ZIP. Add --native on Linux for C++ parity."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import patch as p

# Use the actual Windows app core; only the hash provider and OS file calls differ.
DRIVER = r"""
#include "core.hpp"
#include <iostream>
using namespace padselect;
int main(int argc, char **argv) {
    if (argc != 2 && argc != 3) return 2;
    try {
        auto image = read(argv[1]);
        const auto k = inspect_image(image);
        auto other = convert(image, k);
        if (convert(other, opposite(k)) != image) return 3;
        if (argc == 3) {
            auto dest = export_copy(argv[1], argv[2], k, sha(image));
            std::cout << dest.filename().string();
        } else {
            std::cout << (trial(k) ? "trial" : "known") << (unpatched(k) ? "-base" : "-edit")
                      << " " << sha(other);
        }
    } catch (const Error& e) { std::cout << "refused"; }
}
"""


def require(ok, what):
    if not ok:
        raise AssertionError(what)


def run(original, native, d):
    stock = p.read_input(original)
    require(p.sha(stock) == p.ORIGINAL, 'Need official input')
    edited = p.transform(stock)
    src = d/'m3nu.bin'
    driver = d/'driver'
    if native:
        (d/'driver.cpp').write_text(DRIVER)
        subprocess.run(['g++','-std=c++17','-Wall','-Wextra','-Werror','-O2',
                        '-I',ROOT/'source/win',d/'driver.cpp','-lcrypto','-o',driver], check=True)
    counts = {'accepted':0,'refused':0}

    def expect(data, answer='refused'):
        try:
            is_edit, trial = p.inspect_image(data, try_compatible=True)
            output = p.transform(data, is_edit, try_compatible=True)
            require(p.transform(output, not is_edit, try_compatible=True) == data, 'round trip')
            actual = ('trial' if trial else 'known')+('-edit' if is_edit else '-base')+' '+p.sha(output)
        except ValueError:
            actual = 'refused'
        require(actual == answer, (p.sha(data), actual, answer))
        if native:
            src.write_bytes(data)
            require(subprocess.check_output([driver,src]).decode() == answer, ('C++ disagrees', p.sha(data)))
        counts['refused' if answer == 'refused' else 'accepted'] += 1

    def mutate(blob, index, val=1):
        v = bytearray(blob)
        v[index] ^= val
        return bytes(v)

    expect(stock, 'known-base '+p.PATCHED)
    expect(edited, 'known-edit '+p.ORIGINAL)
    require((len(p.guards()),sum(b-a for a,b,*_ in p.guards())) == (34,20959),'guard coverage')
    for blob in (stock,edited):
        for a,b,*_ in p.guards():
            for i in {a,(a+b)//2,b-1}:
                expect(mutate(blob,i))
        for i in (0xB22B,0xB3A1,0xBAA4,0x1C681,0x1C6B4,0x1C6C7,0x1F516,0x1F525,0x1F6D7,0xFFDC):
            expect(mutate(blob,i))
        for conflict in (b'P2SLOT01',bytes.fromhex('00f5c1'),bytes.fromhex('d7f6c1'),
                         bytes.fromhex('b801ff'),bytes.fromhex('3f02ff')):
            expect(blob[:0x25000]+conflict+blob[0x25000+len(conflict):])
        expect(blob[:0xb200]+b'\0'+blob[0xb200:-1])
        expect(blob+b'x')
        expect(blob[:-1])
    edits=p.delta()
    for mask in range(1, (1 << len(edits))-1):
        mixed=bytearray(stock)
        for bit,(off,_,after) in enumerate(edits):
            if mask & (1<<bit):
                mixed[off:off+len(after)//2]=bytes.fromhex(after)
        expect(mixed)
    print('PASS 34 protected windows on both sides, partial combinations, moved code, collisions and sizes')

    def cli(*args, ok=True, script=ROOT/'patch.py'):
        r=subprocess.run([sys.executable,'-B',script,*args],capture_output=True,
                         env=dict(os.environ,PYTHONUTF8='1'))
        require(r.returncode == (0 if ok else 1),r.stderr)
        return r

    require(stock[0x20070:0x20079]==b'Main Menu','C2 menu title')
    require(stock[0x32d64:0x32d6e].lower()==b'new folder','C3 menu title')
    for n,changes in enumerate(((0x20075,), (0x32d68,), (0x20075,0x32d68),
                                (0xffdc,0xffde,0xffd3))):
        variant, expected = stock, edited
        for i in changes:
            mask = 32 if i >= 0x20000 else 1
            variant, expected = mutate(variant,i,mask), mutate(expected,i,mask)
        expect(variant,'trial-base '+p.sha(expected))
        expect(expected,'trial-edit '+p.sha(variant))
        require(sum(a!=b for a,b in zip(variant,expected)) == 459,'change count')
        src.write_bytes(variant)
        work=d/str(n)
        work.mkdir()
        cli('apply',src,'--out',work,ok=False)
        cli('restore',src,'--out',work,'--try-compatible',ok=False)
        cli('check',src,ok=False)
        require(b'TRIAL' in cli('check',src,'--try-compatible').stdout, 'warning')
        require(not list(work.iterdir()),'read-only check')
        for action,blob in [('apply',variant),('restore',expected)]:
            src.write_bytes(blob)
            out=work/action
            out.mkdir()
            cli(action,src,'--try-compatible','--out',out)
            result,=out.iterdir()
            require('TRIAL' in result.name,'trial naming')
            files={f.relative_to(result).as_posix():f.read_bytes() for f in result.rglob('*') if f.is_file()}
            require(files['original/'+p.MEMBER]==variant,'original')
            if action=='apply':
                require(files['patched/'+p.MEMBER]==expected,'candidate')
            else:
                require('patched/'+p.MEMBER not in files,'restore layout')
            require(b'TRIAL' in files['REPORT.txt'] and len(files)==(4 if action=='apply' else 3),'report')
            for line in files['SHA256SUMS.txt'].decode().splitlines():
                h,rel=line.split('  ')
                require(h==p.sha(files[rel]),'SHA export')
            if native:
                other=out/subprocess.check_output([driver,src,out]).decode()
                require(files=={f.relative_to(other).as_posix():f.read_bytes() for f in other.rglob('*')
                               if f.is_file()},'C++ and CLI export differences')
            require(src.read_bytes()==blob, 'modified input')
            if action=='restore':
                cli('apply',src,'--try-compatible','--out',work,ok=False)
                cli('restore',src,'--out',work,ok=False)

    # Tampered compatibility data must never produce an export.
    alt=d/'alt'
    alt.mkdir()
    for file in ('patch.py','delta.json','compat.json'):
        shutil.copyfile(ROOT/file,alt/file)
    src.write_bytes(variant)
    (alt/'compat.json').write_bytes((alt/'compat.json').read_bytes()+b' ')
    bad=d/'no-output'
    bad.mkdir()
    r=cli('apply',src,'--out',bad,'--try-compatible',ok=False,script=alt/'patch.py')
    require(b'compat.json' in r.stderr,'profile hash')
    z=d/'unknown.zip'
    with zipfile.ZipFile(z,'w') as opened:
        opened.writestr(p.MEMBER,variant)
    cli('apply',z,'--out',bad,'--try-compatible',ok=False)
    src.write_bytes(mutate(variant,0x3b901))
    cli('apply',src,'--out',bad,'--try-compatible',ok=False)
    require(not list(bad.iterdir()),'unexpected file on rejection')
    print('PASS modified resource fixtures, strict/trial, metadata, ZIP gate, reverse and disk checks')
    print('PASS',counts,'Python + C++ parity' if native else 'Python only')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('official',type=Path)
    parser.add_argument('--native', action='store_true')
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        run(args.official,args.native,Path(tmp))
