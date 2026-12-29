#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Loopback QUsb2Snes responses for a real PowerShell 7 reader process.
python3 test_reader.py patched/m3nu.bin [--stock original/m3nu.bin] [--legacy old/m3nu.bin] [--rc rc1/m3nu.bin]
Needs PWSH (defaults to pwsh), Python 3.9+, websockets 14+. No device, game or SD card.
"""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

if not __debug__:
    raise SystemExit('Run without -O')
root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('image', type=Path)
parser.add_argument('--script', type=Path, default=root / 'Read-PadSelect.ps1')
for option in ('legacy', 'stock', 'rc'):
    parser.add_argument('--' + option, type=Path)
args = parser.parse_args()
img = args.image.read_bytes()
assert len(img) == 0x80000
assert img[0x1F516:0x1F526] == b'P2SLOT01' + bytes.fromhex('0028002100240022')
assert img[0xB22A:0xB22E] == bytes.fromhex('2226F5C1')
images = {}

# MATCH and CHECK both indicate successful read-only inspection, regardless of PC settings.
match = {
    'p2': 'STATE_PORT=2P', 'unplugged-or-idle': '区別できません', 'stm32': 'MK3_BOARD=2',
    'slot1': '選択=1', 'slot2': '選択=2', 'slot3': '選択=3', 'mouse': '2BF0=0011',
    'empty': 'SDマスク=00',
}
check = {
    'p1': 'STATE_PORT=1P', 'normal': 'STATE_PORT=ON', 'p1-only': 'STATE_PORT=1P',
    'off': 'STATE_PORT=OFF', 'inactive': 'STATE_PORT=DISABLED',
    'gsu': 'Super FX', 'dkc': 'X＋R', 'remap': '標準の Start', 'remap-slot': '標準の Start',
    'physical': '物理2Pの利用', 'buttons-off': 'ゲーム中のボタン操作',
    'menu-off': 'ゲーム中メニュー', 'slots-off': 'ステートスロットを ON',
    'menu-keys': 'メニューキーは標準', 'cfg-keys': 'メニューキーは標準',
    'ra-off': 'RetroAchievements', 'ra-bits': 'RetroAchievements', 'host': '実績ホスト',
    'source': '入力の待機', 'p2-ffff': 'PAD2=FFFF', 'p2-active': '入力の待機',
    'p1-active': '入力の待機', 'held': '入力の待機', 'bad-mask': 'SDマスク・常駐',
    'bad-staged': 'SDマスク・常駐', 'bad-flag': 'ロードフラグ', 'bad-last': '処理記録',
    'bad-slot': 'SDマスク・常駐', 'bad-core': '通常コア', 'bad-id': '対応フック',
}
stop = {
    'multiple': '1台', 'wrongversion': 'バージョン', 'badboard': 'Mk.III を確認',
    'menu': 'オフライン', 'hardcore': 'オフライン', 'oversize': '応答が長すぎ',
    'bad-jsl': 'PADSELECT_VERSION=UNKNOWN', 'marker-only': 'PADSELECT_VERSION=UNKNOWN',
    'changed-marker': '状態が変わりました', 'changed-init': '状態が変わりました',
    'switch': '状態が変わりました', 'changed-hook': '状態が変わりました',
    'changed-gate': '状態が変わりました', 'changed-key': '状態が変わりました',
    'changed-cfg': '状態が変わりました', 'init': '初期化前', 'invalid': '制御値が想定',
    'state-diff': 'CFG と制御値', 'processing': '処理中', 'pending': '処理中',
    'hook-disabled': 'ゲーム中フックが有効', 'hook-missing': '入力経路',
    'bad-menu': 'メニューの設定', 'ajr': '自動読取',
    'lost-tag': 'TAG', 'lost-witness': 'FF023F', 'bad-dual': '2P設定',
}
stop.update({'cold'+str(i): 'Select＋'+direction for i,direction in enumerate('上右下左',1)})
edits = {
    'bad-choices': 0x1F500, 'bad-table': 0x1F525, 'bad-payload': 0x1F537,
    'bad-pointer': 0xA431, 'bad-call': 0xB3A1, 'bad-busy': 0x1C675, 'bad-delay': 0x1C6AB,
    'bad-vec': 0xFF06, 'bad-input-a': 0xB296, 'bad-input-b': 0xBAA3,
}
stop.update({name: 'PADSELECT_VERSION=UNKNOWN' for name in edits})
for label, version, sha in (
    ('stock', 'STOCK', '5a07494655916c7906f4513d150c70116e001853d273b3a1f61c71f0f3f8c661'),
    ('legacy', '0.1.0', '5b3e4590708757cef79996ab754bfac9a8d3a084e6c80175b3ba5ebb07a268ee'),
    ('rc', 'UNKNOWN', 'e524791838ffffd0eb64c26a976ee8f007ca094a6a27ca7d3e3bc2f46652435f'),
):
    path = getattr(args, label)
    if path:
        images[label] = path.read_bytes()
        assert hashlib.sha256(images[label]).hexdigest() == sha
        stop[label] = 'PADSELECT_VERSION=' + version
if 'rc' in images:
    for a, n in ((0x1F516, 16), (0xB22A, 4)):
        assert images['rc'][a:a+n] == img[a:a+n]


def memory(case, address, count, index):
    a, n, again = address, count, index > 1
    cold_slot = int(case[-1]) if case.startswith('cold') else 0
    if cold_slot: case='init' 
    data = bytearray(n)
    mode = {'off': 0, 'inactive': 5, 'init': 5, 'p1': 3, 'p1-only': 3, 'invalid': 7}.get(case, 1)
    two = mode == 1 and case != 'normal'
    menu = int(case not in ('menu-off', 'dkc', 'physical'))
    slot = cold_slot or {'slot1': 1, 'slot2': 2, 'slot3': 3, 'bad-slot': 5, 'empty': 1}.get(case, 4)
    if a == 0xFF41C0:
        data[:8] = bytes.fromhex('4e42020200020208')
        data[24] = 1
        data[160:164] = b'3.1\0'
        if case == 'gsu': data[6] |= 4
        if case == 'hardcore': data[6] |= 8
        if case == 'menu': data[3] = 1
        if case == 'host': data[448:450] = b'HS'
        if case == 'switch' and again: data[8] = 2
        if case == 'ra-bits': data[6] |= 16
        if case == 'oversize': data.append(0)
    elif a == 0x2BC0:
        data[:5] = bytes.fromhex('53ac030101')
        if case == 'badboard': data[4] = 0
        if case == 'stm32': data[4] = 2
        if case == 'bad-id': data[3] |= 4
    elif a == 0x2A18:
        if case != 'hook-missing':
            data[:] = bytes.fromhex('8ff02b00' if case == 'p1-only' else '224ac6c1')
        if case == 'changed-hook' and again: data[0] ^= 1
    elif a == 0x2BF0:
        data[0] = {'mouse': 0x11, 'p1-active': 0x80}.get(case, 0)
    elif 0xC00000 <= a < 0xC80000:
        start = a - 0xC00000
        data[:] = images.get(case, img)[start:start+n]
        pos = edits.get(case, -1)
        if start <= pos < start + n: data[pos - start] ^= 1
        if start == 0xB22A:
            if case == 'bad-jsl': data[:] = bytes.fromhex('2216f5c1')
            if case == 'changed-init' and index == 3: data[0] ^= 1
        if case == 'changed-marker' and start == 0x1F516 and again: data[0] ^= 1
        if case == 'marker-only' and start == 0x1F500: data[38:49] = bytes(11)
    elif a == 0xFF0100:
        data[17] = int(case != 'hook-disabled')
        data[18] = int(case not in ('buttons-off', 'physical', 'dkc'))
        data[0xA3] = mode
        data[0xA5] = int(case != 'slots-off')
        data[0xB8] = 0xA5 if two and case != 'lost-tag' else 0
        data[0x13F] = 2 if two and case != 'lost-witness' else 0
        if case == 'changed-cfg' and again: data[0x13F] = 0
        data[0x1D3] = int(case not in ('inactive', 'bad-dual', 'p1-only'))
        data[0x13D] = menu
        if case != 'cfg-keys': data[0x147:0x149] = bytes.fromhex('3042')
    elif a == 0xFE1000:
        data[18] = 3 if case == 'state-diff' else mode
        data[19] = 0xFF if case == 'bad-flag' else 0x55
        data[2:6] = bytes.fromhex('50006000' if case in ('dkc', 'remap') else '10102010')
        data[15] = slot
        data[17] = 0x40 if case == 'remap-slot' else 0x20
        if case == 'init': data[:2] = b'\x01\x01'
        if case == 'processing': data[12] = 1
        if case == 'pending': data[15] |= 128
        if case == 'held': data[8:10] = b'\x10\x10'
        if case == 'changed-key' and again: data[3] ^= 1
    elif a == 0xF90700:
        data[0] = 0x80 if case == 'ajr' else 0x81
    elif a == 0xFF0710:
        data[0] = 0 if case == 'bad-menu' else menu
        data[4] = int(case == 'gsu')
        data[8] = int(case == 'bad-core')
        data[6] = {'empty': 0, 'bad-mask': 16, 'bad-staged': 7}.get(case, 15)
        data[11] = 0 if case == 'empty' else slot
        if case == 'changed-gate' and again: data[11] = 2
    elif a == 0xFF0364:
        data[0] = int(case != 'ra-off')
    elif a == 0xFF0704:
        if case != 'menu-keys': data[:] = bytes.fromhex('3042')
    elif a == 0xFF0C00:
        if case == 'bad-last': data[2] = 1
        if case in ('slot1', 'slot2', 'slot3'): data[3] = (0, 0x28, 0x21, 0x24)[slot]
    elif a == 0xFF07E2:
        if case == 'source': data[0] = 1
        if case == 'p2-active' and not again: data[2] = 0x80
        if case == 'p2-ffff': data[2:] = b'\xff\xff'
    else:
        raise AssertionError(f'Unexpected address {a:x}')
    assert len(data) == n + (case == 'oversize' and a == 0xFF41C0)
    return bytes(data)


async def test(case, needle):
    seen, errors, reads = [], [], {}

    async def handle(ws):
        try:
            async for message in ws:
                assert isinstance(message, str)
                msg = json.loads(message)
                op, space, items = msg['Opcode'], msg['Space'], msg['Operands']
                seen.append(op)
                assert op in ('DeviceList', 'Attach', 'Info', 'GetAddress') and isinstance(items, list)
                if op == 'DeviceList':
                    assert items == []
                    await ws.send(json.dumps({'Results': ['SD2SNES X'] * (1 + (case == 'multiple'))}))
                elif op == 'Attach':
                    assert items == ['SD2SNES X']
                elif op == 'Info':
                    assert items == []
                    await ws.send(json.dumps({'Results': ['3.0' if case == 'wrongversion' else '3.1', 'n', 'game']}))
                else:
                    a, n = [int(t, 16) for t in items]
                    assert space == ('CMD' if a in (0x2BC0, 0x2A18, 0x2BF0) else 'SNES')
                    reads[a] = reads.get(a, 0) + 1
                    data = memory(case, a, n, reads[a])
                    if n > 128:
                        await ws.send(data[:112])
                        await ws.send(data[112:])
                    else:
                        await ws.send(data)
        except ConnectionClosed:
            pass
        except Exception as exc:
            errors.append(exc)

    async with serve(handle, '127.0.0.1', 0) as server:
        tcp = server.sockets[0].getsockname()[1]
        proc = await asyncio.create_subprocess_exec(
            os.environ.get('PWSH', 'pwsh'), '-NoProfile', '-NoLogo', '-NonInteractive',
            '-File', str(args.script), '-Port', str(tcp),
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        try:
            out = (await asyncio.wait_for(proc.communicate(), 40))[0].decode('utf-8')
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
        if proc.returncode != int(case in stop) or needle not in out or errors or not seen:
            raise AssertionError((case, proc.returncode, out, errors, seen))
        assert ('PC_2P_SETTINGS=MATCH' in out) == (case in match), (case, out)
        assert ('PC_2P_SETTINGS=CHECK' in out) == (case in check), (case, out)
        if case not in stop:
            assert 'PADSELECT_SLOT=P2SLOT01' in out and 'PADSELECT_VERSION=0.1.1' in out
            for loc in (0xC1F516, 0xC0B22A, 0x2A18, 0xFF07E2, 0xFF0100, 0xFE1000):
                assert reads[loc] >= 2
        if case in images or 'PADSELECT_VERSION=UNKNOWN' in out:
            assert 'PADSELECT_SLOT=UNAVAILABLE' in out and 'PADSELECT_SLOT=P2SLOT01' not in out
            assert 0xFF0100 not in reads
        print('PASS', case, flush=True)


async def main():
    cases = list({**match, **check, **stop}.items())
    for i in range(0, len(cases), 3):
        await asyncio.gather(*(test(*case) for case in cases[i:i+3]))
    print('PASS local read-only mock:', len(cases))


if __name__ == '__main__':
    asyncio.run(main())
