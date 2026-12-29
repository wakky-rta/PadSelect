# PadSelect v0.1.2 のビルドと検証

[English](#english) · [利用方法](README.md)

パッチャーは v0.1.2、実機側の差分は v0.1.1（`P2SLOT01`）です。CLI は Python 3.9 以上の標準ライブラリと同梱の `delta.json`、`compat.json` で動きます。Windows 版も同梱のヘッダーからビルドでき、ファームウェアは不要です。

[公開用ワークフロー](https://github.com/wakky-rta/PadSelect/blob/v0.1.2/.github/workflows/prerelease-v0.1.2.yml)ではツールチェーンの SHA-256 を確認し、ビルドした EXE と配布 ZIP をそれぞれ事前に検証した値と照合します。互換判定と Windows での共通処理の試験時のみ公式 v3.1 を取得します。GUI の起動も別途検査します。配布 ZIP の再生成には Git タグ v0.1.2 のソースと、空の `dist` を使います。以下のビルド後に `python3 -B .github/release/package.py` を実行してください。

## Windows x64 版

PadSelect のルートを作業ディレクトリにします。ビルド例は Debian 13 x86-64、MinGW-w64 12.0.0、GCC 14.2（Win32 スレッド）、binutils 2.44 です。Debian では `g++-mingw-w64-x86-64-win32` と `binutils-mingw-w64-x86-64` を使用します。

~~~sh
sh source/win/build.sh
sha256sum source/win/Plus31-PadSelect.exe
x86_64-w64-mingw32-objdump -p source/win/Plus31-PadSelect.exe | grep 'DLL Name'
~~~

`source/win/` に GUI と試験用の `test_core.exe` を生成します。上記環境で繰り返しビルドした未署名 GUI の SHA-256 は `12939d2bae52939da5a7e4ceb626a6d5d88da0aecda38698ea9e4ca8a56f61fe` です。ツールチェーンが異なる場合は値が変わり得ます。

Windows で共通処理を試す場合は、公式の原本と未作成の作業フォルダーを指定します。試験データはそのフォルダーに残ります。

~~~powershell
.\source\win\test_core.exe .\sd2snes\m3nu.bin .\test-new
~~~

## 互換判定と共通処理

以下は Linux の同じシェルで実行します。入力パスを各自の PC 上のファイルに置き換え、実行ごとに新しい `OUT` を使います。[公式 v3.1](https://github.com/ludufre/sd2snes/releases/tag/v3.1) の Mk.III 用原本、Python 3.10 以上、g++、`libssl-dev` を用意してください。テストでは Python の `-O` を使わないでください。

~~~sh
set -eu
BASE=/path/to/sd2snes/m3nu.bin
OUT=$(mktemp -d)
python3 -B tests/test_compat.py "$BASE" --native
g++ -std=c++17 -O2 -Wall -Wextra -Werror source/win/test_core.cpp -lcrypto -o "$OUT/test_core"
"$OUT/test_core" "$BASE" "$OUT/core"
~~~

Python 単独なら `--native` を外し、コンパイルと実行の 2 行を省略できます。比較試験では Python と C++ の判定が 310 件（受理 10、拒否 300）で一致し、Linux 版の共通処理試験は 88 項目に合格しました。Linux では OpenSSL と Linux 用ファイル処理を使うため、Windows の BCrypt、ファイル操作、GUI は別途確認してください。試験用に一部を変更した v3.1 で将来の実機互換性は保証できません。

## 定義ファイルと診断スクリプトの再生成

`cc65`（実績 2.19-2）の `ca65` と `ld65` を使用します。5 回の `cmp` がすべて無出力で終了すれば一致です。JSON は改行も含めて照合します。生成された PowerShell スクリプトは BOM 付き UTF-8、CRLF です。

~~~sh
python3 -B source/rebuild.py "$BASE" "$OUT/patch"
cmp "$OUT/patch/delta.json" delta.json
cmp "$OUT/patch/patch_data.h" source/win/patch_data.h
python3 -B source/make_profile.py "$BASE" "$OUT/profile"
cmp "$OUT/profile/compat.json" compat.json
cmp "$OUT/profile/compat_data.h" source/win/compat_data.h
python3 -B source/diagnose/make_reader.py delta.json "$BASE" "$OUT"
cmp "$OUT/Read-PadSelect.ps1" Read-PadSelect.ps1
~~~

## 配布内容の検査

上でビルドした GUI を新しい作業コピーの直下に置き、公式のファームウェア配布 ZIP をそのまま指定します。EXE の埋め込みデータ、日本語・英語の表示、CLI の適用と復元を照合します。EXE は起動しません。

~~~sh
ZIP=/path/to/sd2snes_firmware_v3.1.zip
test ! -e Plus31-PadSelect.exe
cp source/win/Plus31-PadSelect.exe .
python3 -B tests/test_package.py "$ZIP"
~~~

## 追加のオフライン試験

65C816 の一部の命令を実行し、入力元、スロット変更、セーブ・ロード処理の入口を調べます。ゲーム ROM、実機、SD カードは不要です。映像、音声、実機タイミング、保存・復元処理の完走は試験範囲外です。

~~~sh
python3 -B patch.py apply "$BASE" --out "$OUT"
NEW=$(find "$OUT" -path '*/patched/sd2snes/m3nu.bin' -print -quit)
test -f "$NEW"
python3 -B tests/qa_cpu.py "$BASE" --stock
python3 -B tests/qa_cpu.py "$NEW"
python3 -B tests/test_all_pads.py "$NEW"
~~~

- `qa_cpu.py` の v7.1 コールバック確認は任意です。`save4.inc` と `load4.inc` がある場合は `--v71-source` にそのディレクトリを指定します。
- 旧版との入力比較は、v0.1.0 適用済みファイルのパスを `OLD` に設定し、`python3 -B tests/test_dkc.py "$NEW" "$OLD"` を実行します。

MCU の入力判定と設定の保存・読込には、Linux の C コンパイラーと [v3.1 ソース](https://github.com/ludufre/sd2snes/tree/v3.1)（LF 改行）が必要です。公式の C コードをホスト用にコンパイルし、入出力を模擬します。

~~~sh
SRC=/path/to/sd2snes-3.1
python3 -B tests/test_mcu_gate.py "$NEW" "$SRC"
python3 -B tests/qa_cfg/run.py "$SRC"
~~~

設定試験は公式ソースの15ファイルを照合し、旧設定4例と全体・ゲーム別の設定120通りを各2回読み込みます。SD の入出力と共有メモリを模擬します。サニタイザーを使う場合は `QA_SANITIZE=1 python3 -B tests/qa_cfg/run.py "$SRC"` を実行します。

PC 連携と 2P 未接続の模擬試験には [Savestate2snes Plus31 v0.5.2 の公開ソース](https://github.com/wakky-rta/Savestate2snes-Plus31/tree/v0.5.2/Plus31) を使用できます。試験コードには v0.5.1 の表記が残っていますが、両版で試験対象の入力処理と通信コードは共通です。v0.5.1 の配布物を使う場合は `Q` に `source/Plus31` のパスを指定します。

~~~sh
Q=/path/to/Savestate2snes-Plus31-0.5.2/Plus31
python3 -B tests/test_p2slot01.py "$NEW" "$Q" --stock "$BASE" --mcu-source "$SRC"
python3 -B tests/test_unplugged.py "$NEW" "$Q" "$SRC"
~~~

通信試験では信頼できる同版のソースと `pkg-config`、Qt 5 開発ファイル（Core、Network、WebSockets）、Python の `websockets==16.0` を使用します。テストプログラムをビルドしてローカルの模擬サーバーに接続します。

~~~sh
g++ -std=c++17 -O1 -fPIC -DPLUS31 -I"$Q/plus31" -I"$Q" \
  "$Q/tests/directprobe.cpp" "$Q/plus31/bridge.cpp" \
  $(pkg-config --cflags --libs Qt5Core Qt5Network Qt5WebSockets) -o "$OUT/directprobe"
python3 -B tests/test_bridge.py "$NEW" "$Q" "$OUT/directprobe"
~~~

通信試験に v0.1.0 のメニュー比較も含める場合は `--old "$OLD"` を追加します。

診断試験は `NEW` と `BASE` があれば PC 連携試験と独立して実行できます。PowerShell 7（確認版 7.5.13）と Python の `websockets` 14 以上が必要です。`pwsh` が PATH にない場合は環境変数 `PWSH` に実行ファイルのフルパスを指定します。

~~~sh
python3 -B tests/test_reader.py "$NEW" --stock "$BASE"
~~~

---

# English

## Building and testing PadSelect v0.1.2

The patcher is v0.1.2. The console patch remains v0.1.1 (`P2SLOT01`). The CLI uses Python 3.9+ and the bundled `delta.json` and `compat.json`. The Windows build uses the included headers and requires no firmware.

The [release workflow](https://github.com/wakky-rta/PadSelect/blob/v0.1.2/.github/workflows/prerelease-v0.1.2.yml) verifies the toolchain hashes and compares both the compiled EXE and the Windows ZIP to their reviewed SHA-256 values. It retrieves stock v3.1 only for compatibility and Windows core tests. The GUI smoke test runs separately. To reproduce the release ZIP, use the repository at tag v0.1.2 with an empty `dist` and run `python3 -B .github/release/package.py` after the build below.

### Windows x64

Run from the PadSelect root. The reference build used Debian 13 x86-64, MinGW-w64 12.0.0, GCC 14.2 with Win32 threads and binutils 2.44. The Debian packages are `g++-mingw-w64-x86-64-win32` and `binutils-mingw-w64-x86-64`.

~~~sh
sh source/win/build.sh
sha256sum source/win/Plus31-PadSelect.exe
x86_64-w64-mingw32-objdump -p source/win/Plus31-PadSelect.exe | grep 'DLL Name'
~~~

The GUI and `test_core.exe` appear under `source/win/`. Repeated builds of the unsigned GUI produced SHA-256 `12939d2bae52939da5a7e4ceb626a6d5d88da0aecda38698ea9e4ca8a56f61fe`. A different toolchain can change this value.

To test the shared code on Windows, specify the original menu and a directory that does not yet exist. The test leaves its files there.

~~~powershell
.\source\win\test_core.exe .\sd2snes\m3nu.bin .\test-new
~~~

### Compatibility and shared code

Run the Linux examples in one shell. Replace input paths with local paths and use a fresh `OUT` for each run. Use the original Mk.III menu from [v3.1](https://github.com/ludufre/sd2snes/releases/tag/v3.1), Python 3.10+, g++ and `libssl-dev`. Keep Python assertions enabled.

~~~sh
set -eu
BASE=/path/to/sd2snes/m3nu.bin
OUT=$(mktemp -d)
python3 -B tests/test_compat.py "$BASE" --native
g++ -std=c++17 -O2 -Wall -Wextra -Werror source/win/test_core.cpp -lcrypto -o "$OUT/test_core"
"$OUT/test_core" "$BASE" "$OUT/core"
~~~

For Python alone, omit `--native` and the last two lines. Python and C++ agreed on 310 inputs (10 accepted, 300 rejected). All 88 Linux checks passed. Linux uses OpenSSL and Linux file operations. Test Windows BCrypt, file handling and the GUI separately. Modified v3.1 inputs cannot establish hardware compatibility with future releases.

### Regenerate the data and diagnostic script

Use `ca65` and `ld65` from cc65 (tested with 2.19-2). Each of the five `cmp` commands should exit silently with status zero. Preserve JSON line endings and keep the generated PowerShell script in UTF-8 with BOM and CRLF.

~~~sh
python3 -B source/rebuild.py "$BASE" "$OUT/patch"
cmp "$OUT/patch/delta.json" delta.json
cmp "$OUT/patch/patch_data.h" source/win/patch_data.h
python3 -B source/make_profile.py "$BASE" "$OUT/profile"
cmp "$OUT/profile/compat.json" compat.json
cmp "$OUT/profile/compat_data.h" source/win/compat_data.h
python3 -B source/diagnose/make_reader.py delta.json "$BASE" "$OUT"
cmp "$OUT/Read-PadSelect.ps1" Read-PadSelect.ps1
~~~

### Package check

Copy the built GUI to the root of a fresh working copy. Supply the original firmware release ZIP. This checks embedded EXE data, Japanese and English menu labels, CLI application and reversal without launching the GUI.

~~~sh
ZIP=/path/to/sd2snes_firmware_v3.1.zip
test ! -e Plus31-PadSelect.exe
cp source/win/Plus31-PadSelect.exe .
python3 -B tests/test_package.py "$ZIP"
~~~

### Optional offline tests

Run a subset of 65C816 instructions to check input selection, slot switching and entry into save and load routines. No game ROM, console or SD card is required. These tests do not cover video, audio, real timing or completion of actual saves and loads.

~~~sh
python3 -B patch.py apply "$BASE" --out "$OUT"
NEW=$(find "$OUT" -path '*/patched/sd2snes/m3nu.bin' -print -quit)
test -f "$NEW"
python3 -B tests/qa_cpu.py "$BASE" --stock
python3 -B tests/qa_cpu.py "$NEW"
python3 -B tests/test_all_pads.py "$NEW"
~~~

- The v7.1 callback check in `qa_cpu.py` is optional. Supply the directory containing `save4.inc` and `load4.inc` via `--v71-source` if available.
- For an input comparison with the older patch, set `OLD` to a v0.1.0 patched menu and run `python3 -B tests/test_dkc.py "$NEW" "$OLD"`.

The MCU input and settings tests compile portions of the [v3.1 sources](https://github.com/ludufre/sd2snes/tree/v3.1) on Linux with simulated I/O. Keep LF line endings and provide a C compiler.

~~~sh
SRC=/path/to/sd2snes-3.1
python3 -B tests/test_mcu_gate.py "$NEW" "$SRC"
python3 -B tests/qa_cfg/run.py "$SRC"
~~~

The configuration test verifies 15 upstream files and reads four legacy inputs and 120 global and per-game combinations twice. It simulates SD access and shared memory. To enable sanitizers, run `QA_SANITIZE=1 python3 -B tests/qa_cfg/run.py "$SRC"`.

Use the [public Savestate2snes Plus31 v0.5.2 sources](https://github.com/wakky-rta/Savestate2snes-Plus31/tree/v0.5.2/Plus31) for PC integration and disconnected-port simulations. The tests refer to v0.5.1 because both versions share the input and bridge code under test. For the v0.5.1 package, point `Q` to `source/Plus31`.

~~~sh
Q=/path/to/Savestate2snes-Plus31-0.5.2/Plus31
python3 -B tests/test_p2slot01.py "$NEW" "$Q" --stock "$BASE" --mcu-source "$SRC"
python3 -B tests/test_unplugged.py "$NEW" "$Q" "$SRC"
~~~

The bridge test requires a trusted copy of those sources, `pkg-config`, Qt 5 development files (Core, Network, WebSockets) and Python `websockets==16.0`. It builds a test client and connects to a local simulated server.

~~~sh
g++ -std=c++17 -O1 -fPIC -DPLUS31 -I"$Q/plus31" -I"$Q" \
  "$Q/tests/directprobe.cpp" "$Q/plus31/bridge.cpp" \
  $(pkg-config --cflags --libs Qt5Core Qt5Network Qt5WebSockets) -o "$OUT/directprobe"
python3 -B tests/test_bridge.py "$NEW" "$Q" "$OUT/directprobe"
~~~

Add `--old "$OLD"` to the bridge test to include the v0.1.0 menu comparison.

The diagnostic reader test runs independently of the PC integration tests once `NEW` and `BASE` are set. Install PowerShell 7 (tested with 7.5.13) and Python `websockets` 14+. If `pwsh` is outside PATH, set `PWSH` to its full path.

~~~sh
python3 -B tests/test_reader.py "$NEW" --stock "$BASE"
~~~
