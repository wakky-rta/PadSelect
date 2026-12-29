#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""PadSelect Mk.III v0.1.2 / 公式 v3.1 または固定位置の互換性検査。Python 3.9+。"""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import sys
import tempfile
import zipfile

SIZE = 524288
ORIGINAL = '5a07494655916c7906f4513d150c70116e001853d273b3a1f61c71f0f3f8c661'
PATCHED = '472235b88225038ac00e147a6019fcfa127ea85c3cefc58e51b68d00918a2402'
RC1 = 'e524791838ffffd0eb64c26a976ee8f007ca094a6a27ca7d3e3bc2f46652435f'
DELTA_SHA = 'f7964006026c2edb8164d4c3a92d3f857a7fd7880024698eeb8691d5817827c9'
PREVIOUS = '5b3e4590708757cef79996ab754bfac9a8d3a084e6c80175b3ba5ebb07a268ee'
ZIP_SHA = 'b1e82c7f1c928b45ca73a4acad82d664ddbd2394a604225ac709863395070b53'
NAME = 'm3nu.bin'
MEMBER = 'sd2snes/' + NAME
VERSION = '0.1.2'
PATCH_VERSION = '0.1.1'
PROFILE_SHA = 'a7da969c80090e14ec4e30da461c3fa18d26d5adafdcfd04b591cb6ef11ec0cf'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_input(path, *, try_compatible=False):
    require(path.is_file() and not path.is_symlink(), '通常のファイルを指定してください。')
    if path.suffix.lower() == '.zip':
        require(path.stat().st_size == 12824333, '公式 v3.1 ZIP とサイズが異なります。更新版は m3nu.bin 単体を指定してください。')
        with path.open('rb') as f:
            require(sha(f.read(12824334)) == ZIP_SHA, '公式 ZIP の SHA-256 と一致しません。更新版は m3nu.bin 単体を指定してください。')
            f.seek(0)
            with zipfile.ZipFile(f) as z:
                require(z.getinfo(MEMBER).file_size == SIZE, 'ZIP 内のサイズが不正です。')
                data = z.read(MEMBER)
    else:
        require(path.name.lower() == NAME, 'Mk.III 用 m3nu.bin を指定してください。')
        with path.open('rb') as f:
            data = f.read(SIZE+1)
    require(len(data) == SIZE, 'm3nu.bin は 524288 バイト必要です。')
    inspect_image(data, try_compatible=try_compatible)
    return data


def guards():
    raw = Path(__file__).with_name('compat.json').read_bytes()
    require(sha(raw) == PROFILE_SHA, 'compat.json の SHA-256 が一致しません。')
    return json.loads(raw)['guards']


def inspect_image(data, *, try_compatible=False):
    """Return (patched, trial). Trial mode is explicit and never accepts an unguarded edit."""
    require(len(data) == SIZE, 'm3nu.bin は 524288 バイト必要です。')
    h = sha(data)
    require(h != PREVIOUS, 'v0.1.0 適用済みです。元の v3.1 を指定してください。')
    require(h != RC1, 'v0.2.0-rc1 です。公式 v3.1 一式の環境で原本を使ってください。')
    if h in (ORIGINAL, PATCHED):
        return h == PATCHED, False
    require(try_compatible, '未知の版または破損ファイルです。SHA-256 = '+h+
            '。更新版を診断するには check に --try-compatible を追加してください。')
    clean = edited = True
    for start, end, label, before, after in guards():
        fingerprint = sha(data[start:end])
        clean = clean and fingerprint == before
        edited = edited and fingerprint == after
        require(clean or edited, f'対象外または一部適用済み。照合失敗　{label} (0x{start:05X}-0x{end-1:05X})')
    require(clean != edited, 'パッチの状態を判定できません。')
    require((data[0xffdc] ^ data[0xffde]) == (data[0xffdd] ^ data[0xffdf]) == 255,
            'ヘッダーのチェックサムと補数が対応しません。')
    require(data.count(b'P2SLOT01') == int(edited), '別の位置に P2SLOT01 が見つかりました。')
    # The explicit lookahead also finds overlapping address patterns.
    for match in ADDRESS.finditer(data):
        i = match.start()
        if edited and (i in (0xa431, 0xb22b, 0xb3a1) or 0x1f500 <= i <= 0x1f6d8-3):
            continue
        raise ValueError(f'追加コードまたは予約領域と競合する可能性がある参照 (0x{i:05X})')
    return edited, True


ADDRESS = re.compile(rb'(?s)(?=.\xf5\xc1|[\x00-\xd7]\xf6\xc1|\xb8\x01\xff|\x3f\x02\xff)')


def delta():
    raw = Path(__file__).with_name('delta.json').read_bytes()
    require(sha(raw) == DELTA_SHA, 'delta.json の SHA-256 が一致しません。')
    meta = json.loads(raw.decode('ascii'))
    require((meta['original'], meta['patched'], meta['version'], meta['size']) ==
            (ORIGINAL, PATCHED, PATCH_VERSION, SIZE), '差分データの版が一致しません。')
    return meta['changes']


def pc_profile(image):
    return (len(image) == SIZE and image[0xb22a:0xb22e] == bytes.fromhex('2226f5c1')
            and image[0x1f516:0x1f526] == b'P2SLOT01' + bytes.fromhex('0028002100240022'))


def transform(data, undo=False, *, try_compatible=False):
    patched, trial = inspect_image(data, try_compatible=try_compatible)
    require(patched == undo, '未適用です。' if undo else '適用済みです。')
    result = bytearray(data)
    end = 0
    for offset, old, new in delta():
        before, after = bytes.fromhex(old), bytes.fromhex(new)
        if undo:
            before, after = after, before
        require(end <= offset < SIZE and 0 < len(before) == len(after), '差分の範囲が不正です。')
        end = offset + len(before)
        require(end <= SIZE and result[offset:end] == before, '変更前の値が一致しません。')
        result[offset:end] = after
    require(inspect_image(result, try_compatible=trial) == (not patched, trial),
            '変換後の SHA-256 または対象処理が一致しません。')
    require(pc_profile(data if undo else result), 'PC 連携用の呼び出し先または番号表が不正です。')
    return bytes(result)


def write_verified(root, relative, data):
    dest = root / relative
    dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open('xb') as f:
        require(f.write(data) == len(data), '書き込みが途中で停止しました。')
        f.flush()
        os.fsync(f.fileno())
    require(dest.read_bytes() == data, '書き込み後の再読込で不一致です。')


def execute(action, path, parent=None, *, try_compatible=False):
    raw = read_input(path, try_compatible=try_compatible)
    patched, trial = inspect_image(raw, try_compatible=try_compatible)
    mode = 'TRIAL / 未確認版' if trial else 'KNOWN / 公式 v3.1'
    print(mode, 'パッチ v'+PATCH_VERSION+' 適用済み' if patched else '未適用', sha(raw))
    if trial:
        print('固定位置の34範囲が一致。破損や他のモジュールとの不整合は判定できません。')
        print('入力の控えと SD のバックアップを保管し、予備 SD で試してください。')
        if patched:
            print('復元できるのはパッチ部分だけです。元の配布物との一致は保証できません。')
    require(action in ('check','apply','restore'), '操作が不正です。')
    if action == 'apply':
        require(not patched, '適用済みです。重複適用を中止しました。')
    if action == 'restore':
        require(patched, '原本です。復元は不要です。')
    inverse = transform(raw,patched,try_compatible=trial)
    require(transform(inverse,not patched,try_compatible=trial) == raw, '逆変換に失敗しました。')
    print('P2SLOT01・対象6か所・メモリ内往復試験 OK。変換先 SHA-256 =',sha(inverse))
    if action == 'check':
        return
    require(parent and parent.is_dir(), '既存の出力先親フォルダーを指定してください。')
    root = Path(tempfile.mkdtemp(prefix='PadSelect-'+('TRIAL-' if trial else '')+action+'-',dir=str(parent.resolve())))
    print('出力先',root)
    write_verified(root, 'INCOMPLETE.txt', b'Incomplete output. Do not use.')
    data = {'original/'+MEMBER:inverse if patched else raw}
    if not patched:
        data['patched/'+MEMBER] = inverse
    for rel, content in data.items():
        write_verified(root, rel, content)
    checks = ''.join(sha(b)+'  '+rel+'\n' for rel,b in data.items())
    write_verified(root, 'SHA256SUMS.txt', checks.encode('ascii'))
    pre, post = (inverse, raw) if patched else (raw, inverse)
    report = [
        'PadSelect v0.1.2 / patch v0.1.1 / P2SLOT01',
        ('TRIAL / 未確認版。固定位置の34範囲が一致。破損や他モジュールとの互換性は未確認です。'
         if trial else 'KNOWN / 公式 v3.1 と適用後のファイル全体の SHA-256 を照合済み。'),
        ('RESTORE / original はパッチ部分を元に戻した結果です。'
         if patched else 'APPLY / original は入力の控えです。'),
        'Original SHA-256  '+sha(pre), 'Patched SHA-256   '+sha(post),
        'P2SLOT01 / 6 edits / round trip OK', ''
    ]
    write_verified(root, 'REPORT.txt', '\r\n'.join(report).encode('utf-8-sig'))
    require(read_input(path,try_compatible=trial)==raw,
            '処理中に入力が変化しました。出力は使わないでください。')
    (root / 'INCOMPLETE.txt').unlink()
    print('書き込み後の照合 OK。SD カードへの自動反映はありません。')
    return root


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version',action='version',version='PadSelect '+VERSION)
    parser.add_argument('action',choices=['check','apply','restore'])
    parser.add_argument('input',type=Path,help='m3nu.bin または公式配布 ZIP')
    parser.add_argument('--out',type=Path,help='新規出力フォルダーの作成先（apply, restore）')
    parser.add_argument('--try-compatible', action='store_true',
                        help='更新版の m3nu.bin を試験照合。固定位置が一致する場合のみ試験適用・復元候補作成を許可')
    args=parser.parse_args()
    if (args.action=='check') == bool(args.out):
        parser.error('apply, restore でのみ --out が必要です。')
    try:
        execute(args.action,args.input,args.out,try_compatible=args.try_compatible)
    except (ValueError,OSError,TypeError,KeyError,zipfile.BadZipFile) as e:
        print('STOP /', e,'今回の出力は使用しないでください。',file=sys.stderr)
        return 1
    return 0

if __name__=='__main__':
    sys.exit(main())
