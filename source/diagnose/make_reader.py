#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Generate Read-PadSelect for the v0.1.1 menu.
python3 make_reader.py delta.json original/m3nu.bin out/Read-PadSelect.ps1
Only the stable ROM offsets used by this profile can be compared in a running game.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
OFFICIAL = '5a07494655916c7906f4513d150c70116e001853d273b3a1f61c71f0f3f8c661'
LEGACY = {
    0xA431: '00F5C1',
    0xB22A: '2216F5C1',
    0xB3A0: '224DF5C1',
    0x1C675: '4C67F6',
    0x1C6A8: '4CCFF5EA',
}
# v0.1.x leaves these vector and pad-sampling instructions alone.
STABLE = {0xFF06: '4AC6C1', 0xB296: 'AFE207FF', 0xBAA3: 'AFE207FF'}
START = 0x1F500


def require(cond, what):
    if not cond:
        raise ValueError(what)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def render(doc, original):
    require(len(original) == doc['size'] == 0x80000 and
            sha(original) == doc['original'] == OFFICIAL, 'expected official v3.1 m3nu.bin')
    require(doc['version'] == '0.1.1', 'wrong reader version')
    patched = bytearray(original)
    changes = {}
    for pos, b, a in doc['changes']:
        old, new = bytes.fromhex(b), bytes.fromhex(a)
        require(pos not in changes and len(old) == len(new) > 0 and
                original[pos:pos + len(old)] == old, f'bad delta at {pos:X}')
        changes[pos] = new
        patched[pos:pos + len(old)] = new
    require(set(changes) == set(LEGACY) | {START}, 'wrong v0.1.1 offsets')
    require(sha(patched) == doc['patched'], 'post-image SHA mismatch')
    payload = changes[START]
    total = len(payload)
    require(387 < total <= 0x700 and not any(original[START:START+total]),
            'unexpected C1 payload')
    require(payload[22:38] == b'P2SLOT01' + bytes.fromhex('0028002100240022') and
            changes[0xB22A] == bytes.fromhex('2226F5C1'), 'bad client ABI')
    checks = []
    for pos, legacy in {**LEGACY, **STABLE}.items():
        n = len(legacy) // 2
        before = original[pos:pos+n].hex().upper()
        if pos in STABLE:
            require(before == legacy, 'guard differs')
        else:
            require(len(changes[pos]) == n, 'different call site length')
        after = patched[pos:pos+n].hex().upper()
        checks.append(f"    '{pos+0xc00000:06X}:{after}:{legacy}:{before}'")
    values = {
        'CHECKS': ',\n'.join(checks), 'BYTES': str(total),
        'STOCK': sha(bytes(total)), 'SHA': sha(payload)
    }
    template = (HERE / 'Read-PadSelect.template.ps1').read_text(encoding='utf-8')
    for name, val in values.items():
        slot = '%%' + name + '%%'
        require(template.count(slot) == 1, 'placeholder ' + name)
        template = template.replace(slot, val)
    require('%%' not in template and not re.search(
        'PutAddress|PutFile|MakeDir|RemoveFile|SendFile', template, re.I), 'unexpected script operation')
    return template.replace('\r\n', '\n').replace('\n', '\r\n').encode('utf-8-sig')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('delta', type=Path)
    ap.add_argument('original', type=Path)
    ap.add_argument('output', type=Path)
    args = ap.parse_args()
    raw = render(json.loads(args.delta.read_text(encoding='utf-8-sig')),
                 args.original.read_bytes())
    path = args.output
    if path.is_dir():
        path = path / 'Read-PadSelect.ps1'
    if path.suffix.lower() != '.ps1':
        raise SystemExit('Expected a .ps1 path or existing directory')
    if path.exists():
        if path.read_bytes() != raw:
            raise SystemExit('File exists. Please use a new output path.')
    else:
        with path.open('xb') as out:
            out.write(raw)
    print(path, sha(raw))


if __name__ == '__main__':
    main()
