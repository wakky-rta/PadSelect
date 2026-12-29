#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Validate and package the PadSelect v0.1.2 Windows x64 pre-release without firmware."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
BUNDLE = 'SD2SNES-Plus31-PadSelect-v0.1.2-win64'
GUI = 'Plus31-PadSelect.exe'
GUI_SHA = '12939d2bae52939da5a7e4ceb626a6d5d88da0aecda38698ea9e4ca8a56f61fe'
SUMS = 'SHA256SUMS.txt'
DOCS = ('README.md', 'CHANGELOG.md', 'BUILD.md', 'DESIGN.md', 'TEST.md')

# Pin the reviewed, version-specific source, license and data files. Never glob the checkout.
INPUTS = """\
ab15fd526bd8dd18a9e77ebc139656bf4d33e97fc7238cd11bf60e2b9b8666c6  COPYING.txt
dbe82b91f37651e10297ee3a900cb4a803f754acc8b822ba28e35728bd5f0b84  Read-PadSelect.ps1
a7da969c80090e14ec4e30da461c3fa18d26d5adafdcfd04b591cb6ef11ec0cf  compat.json
f7964006026c2edb8164d4c3a92d3f857a7fd7880024698eeb8691d5817827c9  delta.json
20390f8a6f3b1e4d7cb45dd8652dabb259bbef688cbad839bcdb0b9ba7252f79  licenses/GCC-14.txt
f891d7e0c56f503a92c7258d540b3d8215852d8387cbca8f1f07c6f4b6e67da6  licenses/GCC-MinGW-w64.txt
3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986  licenses/GPL-3.0.txt
50e5bb66d222c7d4692c2d13670ddcd3664779358e389a026b69a0e0e18e7be5  licenses/MinGW-w64.txt
6dd19bfaa4ad1f68588ab9e39841ba177fa52aa972c612298a1b430e209f89fa  patch.py
fd3bb31b132c88fe3ae3bd8a25f0edf54fc28f9a0dc77527af62467842e5e04c  source/diagnose/Read-PadSelect.template.ps1
226c025613aac55388b8da41d302ce7340da99568405c6503925765bb1128cb1  source/diagnose/make_reader.py
1015b9ceff952046c1818ea41d86aeaa80757939047dd51626e2843a1baca4e5  source/make_profile.py
590ce92f302b4c92f3b5089e5bda45471916f98c534b977656c5e3321a530d9e  source/padselect.cfg
95c2b9e86405ac97a72bccb021a3b4a9255faffea2d3840eb3d54b07757d1064  source/padselect.s
24d16f2bc89d18364cf382e71292f0008c2130fddbdbea1cb96284c971579807  source/rebuild.py
63cb5adbc3d23bebbe0c6738a1977f1980a8eb6eaf7429ce53334553124a81b1  source/win/app.cpp
9869f956d98c9e01317e3bfdc8f2a968e0e93e60900a953a46f087d7f85cb923  source/win/app.manifest
9879b80db45fdb049f7a518fa975b156c1bc8d4d7600d510edffe5e9f8c834ab  source/win/app.rc
e37cd7adb4132369e9aa419b0ec000ecb4fae8b9904c26c810999ba5af415db0  source/win/build.sh
5c18796476cf0edc7351829d10b3afb91329293af3b873b10def22ac1bd6d41a  source/win/compat_data.h
fb10f76c736e31556343d2c2aa4e0a798c9c378184d579d0d9340e8d95d4a63d  source/win/core.hpp
c0f7046b3948c28d517c4c571c05c8624a4afd9653c28e8533415591b32e0f1d  source/win/patch_data.h
bead25ad222b1e79de25f546ef312b3616c24ef5ec53a3ff3f036d4ac5beb29d  source/win/test_core.cpp
93b936ee089787c46d558606d33f584188d73425d07eaab9c28779ee9f61dece  tests/qa_cfg/check.c
242be48c614cf15f38722d596a3b67931c1bcf94de3d88dd8aa921f187dab763  tests/qa_cfg/host.h
8e761c8254ec46ee74c74497ee5622de4757768941009c34ac1975586af36c32  tests/qa_cfg/run.py
48d66a906a310f6ee1c09117442313f8da662747a23a83b95a8466db26be2d99  tests/qa_cpu.py
ba2d7f05f010ce5f8966c4dec8339e2ef3dcab740581eeea96571a3fd496e271  tests/test_all_pads.py
d498865589db074fc5396bb5650bd1e17b3737ea2d68b8d8681c39bf5c99815d  tests/test_bridge.py
326a473a5d4ff11bcc28052d8078d603b4cd99041f64bea13cdf1ace7f841b56  tests/test_compat.py
09aeb0698e6b727685e11b5606522fbe14e2b22aa569958e9f7079a72237ff10  tests/test_dkc.py
5254d430a535af352407daf99c889f1f45888b81e1decc5f97f304dc8b2718a3  tests/test_mcu_gate.py
6b0c9b1bdec820b2a0ae47497b4b5cdfc105a77261d29299c1ab2be0b68fd971  tests/test_p2slot01.py
df11874400822260082dd259329d64beb0c292f4bf9a0942d7c1cbd2bf940dda  tests/test_package.py
119264e676c16dac485da3768a42af3f93a461f81a804a39d3e343c79cb5645b  tests/test_reader.py
3d4ba8a42e54025659d097fcf518683a2cbe8a64c79b394db453f3cd694a2f65  tests/test_unplugged.py
"""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(name):
    path = ROOT / name
    require(path.is_file() and path.resolve() == path, f'Expected a regular file: {name}')
    return path.read_bytes()


def verify(files):
    exe = files[GUI]
    require(digest(exe) == GUI_SHA, f'Unexpected EXE SHA-256: {digest(exe)}')
    pe, = struct.unpack_from('<I', exe, 0x3c)
    require(exe[:2] == b'MZ' and exe[pe:pe + 6] == b'PE\0\0\x64\x86'
            and exe[pe + 24:pe + 26] == b'\x0b\x02', 'Expected a Windows AMD64 PE32+ image')
    for word in ('v0.1.2', 'v0.1.1', 'P2SLOT01'):
        require(word.encode('utf-16le') in exe, f'Missing GUI marker: {word}')
    version = subprocess.check_output([sys.executable, '-I', '-B', 'patch.py', '--version'], cwd=ROOT)
    require(version.strip() == b'PadSelect 0.1.2', 'Unexpected CLI version')

    cli = files['patch.py']
    delta = json.loads(files['delta.json'])
    profile = json.loads(files['compat.json'])
    reader = files['Read-PadSelect.ps1'].decode('utf-8-sig')
    patches = files['source/win/patch_data.h'].decode('ascii')
    guards = files['source/win/compat_data.h'].decode('utf-8')
    for name in ('delta.json', 'compat.json'):
        require(digest(files[name]).encode() in cli, f'CLI fingerprint mismatch: {name}')
    require(delta['version'] == '0.1.1' and len(delta['changes']) == 6, 'Wrong patch version')
    for key in ('original', 'patched'):
        h = delta[key]
        require(h in patches and h.encode() in cli and h.encode() in exe, f'Mismatched {key} image hash')
    for pos, before, after in delta['changes']:
        record = f'{{0x{pos:x}u,"{before}","{after}"}}'
        require(record in patches and before.encode() in exe and after.encode() in exe,
                f'Patch mismatch at 0x{pos:x}')
        signature = (digest(bytes.fromhex(after)) if pos == 0x1f500
                     else f'{pos + 0xc00000:06X}:{after.upper()}:')
        require(signature in reader, f'Diagnostic mismatch at 0x{pos:x}')
    rows = profile['guards']
    require(profile['profile'] == 'P2SLOT01-v3.1-fixed-1' and len(rows) == 34
            and sum(b - a for a, b, *_ in rows) == 20959, 'Wrong compatibility profile')
    for a, b, label, stock, patched in rows:
        record = f'{{0x{a:05x}, 0x{b:05x}, "{label}", "{stock}", "{patched}"}}'
        require(record in guards and stock.encode() in exe and patched.encode() in exe,
                f'Compatibility mismatch at 0x{a:x}')
    print(f'Verified AMD64 GUI {GUI_SHA}, CLI, diagnostic, 6 edits and 34 compatibility regions')


def checksums(files):
    return ''.join(f'{digest(data)}  {name}\n' for name, data in sorted(files.items())).encode('ascii')


def main():
    files = {}
    for row in INPUTS.splitlines():
        expected, name = row.split('  ', 1)
        data = read(name)
        require(digest(data) == expected, f'Source SHA-256 mismatch: {name}')
        files[name] = data
    for name in DOCS:
        data = read(name)
        require('# English' in data.decode('utf-8') and b'\x00' not in data, f'Unexpected document: {name}')
        files[name] = data
    files[GUI] = read('source/win/' + GUI)
    require(len(files) == len({k.casefold() for k in files}) == 42, 'Unexpected package contents')
    verify(files)
    files[SUMS] = checksums(files)

    out = ROOT / 'dist'
    out.mkdir(exist_ok=True)
    require(not out.is_symlink() and not any(out.iterdir()), 'Use an empty dist directory')
    target = out / (BUNDLE + '.zip')
    with zipfile.ZipFile(target, 'x') as z:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(BUNDLE + '/' + name, (2026, 12, 30, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (0o100755 if name.endswith(('.exe', '.sh')) else 0o100644) << 16
            # Stored entries keep the release byte-identical across zlib versions.
            z.writestr(info, data, compress_type=zipfile.ZIP_STORED)
    with zipfile.ZipFile(target) as z:
        require(z.namelist() == [BUNDLE + '/' + n for n in sorted(files)], 'Invalid ZIP layout')
        for name, data in files.items():
            require(z.read(BUNDLE + '/' + name) == data, f'Archive mismatch: {name}')
    outer = checksums({target.name: target.read_bytes()})
    (out / SUMS).write_bytes(outer)
    print(f'Validated {len(files)} ZIP entries')
    print(outer.decode('ascii'), end='')


if __name__ == '__main__':
    main()
