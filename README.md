# PadSelect v0.1.2

[English](#english) · [実機試験と復旧](TEST.md) · [ビルド](BUILD.md) · [設計](DESIGN.md) · [変更履歴](CHANGELOG.md)

## 概要

SD2SNES+ v3.1 の Mk.III 用メニューに、**ステートの保存・ロード・スロット変更を受け付けるコントローラー**を選ぶ設定を追加する非公式パッチャーです。全体設定とゲーム別設定の両方に対応します。

[Windows x64 版をダウンロード](https://github.com/wakky-rta/PadSelect/releases/tag/v0.1.2) · プレリリースの Assets から `SD2SNES-Plus31-PadSelect-v0.1.2-win64.zip` を選んでください。日本語 GUI の EXE は未署名です。インストールと Python は不要です。

**SD2SNES+ v3.1 に v0.1.1 を適用済みの場合、再適用は不要です。** v0.1.2 で更新したのは PC 側の互換性検査です。v3.1 から生成するファイルは v0.1.1 と同一で、[診断スクリプト](Read-PadSelect.ps1)も `PADSELECT_VERSION=0.1.1` と表示します。

## 開発の意図・背景

[SD2SNES+ v3.1 の選択肢](https://github.com/ludufre/sd2snes/blob/v3.1/snes/kvdata.a65#L221-L226)は ON と OFF です。2P からの操作を有効にしても、1P のショートカットは残ります。ゲーム中の操作と重なると、練習中に保存した地点を上書きしたり、意図せずロードしたりすることがあります。

PadSelect では、1P でゲームを遊びながら、ステート操作だけを 2P に任せられます。ゲームごとに設定すれば、他のゲームの操作方法も維持できます。

## 使い方・クイックスタート

### Windows でパッチを作成する

1. 本体の電源を切り、SD の `sd2snes` フォルダー全体と練習データをバックアップします。予備 SD で [SD2SNES+ v3.1](https://github.com/ludufre/sd2snes/releases/tag/v3.1) 一式の起動を確認し、PC に未加工の `sd2snes/m3nu.bin` を用意します。ファイル名の2文字目は数字の 3 です。
2. Windows 版の ZIP を PC に展開し、`Plus31-PadSelect.exe` を起動します。「ファイルを選択…」で展開済みの `m3nu.bin` を選び、「公式 v3.1 と一致」を確認します。GUI はファームウェアの ZIP を直接読み込めません。
3. 「パッチを作成…」で PC 上の出力先を選びます。完了後に「出力先を開く」を押し、`REPORT.txt` と `SHA256SUMS.txt` を確認します。`original/sd2snes/m3nu.bin` は原本の控えです。
4. 本体の電源を切り、**`patched/sd2snes/m3nu.bin` だけ**を予備 SD の `sd2snes/m3nu.bin` に上書きします。他のファイルは同じ版のまま使います。

PC 上の入力ファイルは上書きされません。GUI でフォルダー名が `INCOMPLETE-` で始まる場合や、Python 版で `INCOMPLETE.txt` が残っている場合は、その出力を使わないでください。

既存パッチへの重ね掛けはできません。v0.1.0 からの更新にも未加工の原本を使います。v0.2.0-rc1 を試した場合は先に v3.1 一式を戻してください。

### 1P で遊び、2P だけでステートを操作する

1. ROM 一覧で対象ゲームにカーソルを合わせ、**Y → ゲーム設定**を開きます。全ゲームに適用する場合は **X → 設定**を開きます。ゲーム別の「標準」は全体設定を引き継ぎます。
2. 「ゲーム中の設定」で「ゲーム中フック」と「2Pコントローラーでも操作」を ON にします。
3. 「ステートセーブの設定」で「ゲーム中のステートセーブ」を **`ON: 2P`** にし、「ステートスロット」を ON にします。設定を保存してゲームを起動し直します。
4. 通常パッド 2 台で、標準の割り当てなら 1 番を選択中に 1P で **Select＋左** を押しても番号が変わらず、2P で同じ操作をすると 4 番に変わることを確認します。保存・ロードは上書きしてよいデータで試してください。

| ゲーム中のステートセーブ | 「2Pコントローラーでも操作」が OFF | 同設定が ON |
| --- | --- | --- |
| OFF | 無効 | 無効 |
| ON | 1P | 1P と 2P |
| ON: 1P | 1P | 1P |
| ON: 2P | 無効 | 2P |

表はステート操作を受け付けるポートを示します。**2P 限定には自動パッド読取が必要です。** 1P が L＋R を押している場合などは、元の入力優先順位により 2P の操作が通らないことがあります。

リセットやゲーム中メニューの呼び出し、メニュー内の操作はポート制限の対象外です。物理パッドでの練習中に 1P のリセットやメニュー呼び出しも防ぎたい場合は、「ゲーム中のボタン操作」と「ゲーム中メニュー」を両方 OFF にします。

### PC から直接操作する場合

[Savestate2snes Plus31](https://github.com/wakky-rta/Savestate2snes-Plus31) と QUsb2Snes を使う場合は、**SD2SNES+ v3.1 の通常 SNES コア**で [PC 連携用の設定](TEST.md)に切り替えます。

1. 上記の 2P 限定設定に加え、「ゲーム中のボタン操作」と「ゲーム中メニュー」を両方 ON、RetroAchievements を ON、モードを Softcore にします。標準のキー割り当てを使い、実績クライアントを終了します。sd2snes+ Link 機器は外しておきます。
2. ゲームを起動し直し、ゲーム中メニューを閉じます。Plus31 の「接続確認」を押し、診断ログに `PADSELECT_SLOT=P2SLOT01` が出ていることを確認します。「Windows から直接操作」を ON、「保存・ロード」と「番号変更・復帰」を両方 2P にします。2P の読み値がゼロなら物理 2P が未接続でも利用できます。1P には自動で切り替わりません。
3. 既存の 4 番があれば、まず **F7** で4番の一時データを PC に取り込みます。**直接操作の F9 は SD の 4 番を上書きします。** F5 は選んだ場面をロードし、現在のプレイ状況を置き換えます。正常終了後に戻るのは選択していたスロット番号です。

[実機試験](TEST.md)で 2P 未接続の動作を確認した組み合わせは『マリオとワリオ』、1P マウス、実機側パッチ v0.1.1、Plus31 v0.5.1 です。Plus31 v0.5.2 との連携は模擬試験で確認しています。

### Python 版

Python 3.9 以上の標準ライブラリで動作します。`patch.py`、`delta.json`、`compat.json` を同じフォルダーに置いて実行します。`check` は読み取り専用です。`--out` には既存の親フォルダーを指定します。公式 v3.1 の配布 ZIP はそのまま入力できます。

~~~powershell
python .\patch.py check .\sd2snes\m3nu.bin
python .\patch.py apply .\sd2snes\m3nu.bin --out .
~~~

### 更新されたメニューを試す場合

全体の SHA-256 が未知の版では、未加工の `m3nu.bin` 単体を使います。GUI は固定位置の検査に合格すると「試験適用…」を表示し、出力前に確認を求めます。Python 版は操作ごとに `--try-compatible` が必要です。次の 2 行目を実行すると試験用コピーを作成します。

~~~powershell
python .\patch.py check .\sd2snes\m3nu.bin --try-compatible
python .\patch.py apply .\sd2snes\m3nu.bin --try-compatible --out .
~~~

`TRIAL` の付いた出力は実機互換性が未確認です。検査範囲外の破損や付属モジュールの変更により、起動不能やデータ消失が起こり得ます。先に復元候補を作り、保管した原本と SHA-256 が一致することを確認してください。[検査の限界](DESIGN.md)を確認し、更新版一式を入れた予備 SD とテスト用セーブで、物理パッドの操作だけを試してください。

### 元に戻す

全体とゲーム別の `ON: 1P` / `ON: 2P` を以前の ON、OFF または継承に戻して保存し、電源を切って控えの原本に戻します。原本がない場合は GUI で適用済みのコピーを選択して「原本を復元…」を押すか、以下の例の入力先を実際のパスに置き換えます。

~~~powershell
python .\patch.py restore .\patched\sd2snes\m3nu.bin --out .
~~~

復元結果は新しいフォルダーの `original/sd2snes/m3nu.bin` に保存されます。未確認版では GUI で「復元候補を作成…」を選ぶか、CLI の `restore` に `--try-compatible` を追加します。パッチの6か所以外の変更はそのまま残ります。設定や失われたセーブは復元されません。

## 内部処理の詳細

### ファイルの判定と変換

[Windows 版](source/win/core.hpp)と [Python 版](patch.py)は、まずファイルサイズと全体の SHA-256 を照合します。

| v3.1 の照合対象（各 524,288 バイト） | SHA-256 |
| --- | --- |
| 原本 | `5a07494655916c7906f4513d150c70116e001853d273b3a1f61c71f0f3f8c661` |
| 適用後 | `472235b88225038ac00e147a6019fcfa127ea85c3cefc58e51b68d00918a2402` |

- **未知の版**では、[固定位置の 34 範囲](compat.json)（合計 20,959 バイト）すべてが適用前か適用後のいずれか一方と一致する必要があります。ヘッダーのチェックサムと補数の対応、`P2SLOT01`、追加コードや予約領域を指す可能性のあるバイト列も検査します。処理の移動には追従しません。
- **適用・復元**では、変更前の値を確認し、[6 か所の差分](delta.json)を変換します。v3.1 で値が変わるのは 459 バイトです。変換後の判定と PC 連携情報を確認し、逆変換で入力と全バイトが一致することを検査します。出力後にファイルを読み直して照合します。

### 実機の入力判定

[実機側の処理](source/padselect.s)は、`EnableIngameSavestate` の 0 を OFF、1 を ON、3 を 1P 限定、5 を 2P 限定に割り当てます。2P 限定の初期化が成功すると、実行時の 2 か所に目印を書き、既存処理が参照する有効値を 1 にします。SD 上の設定値は 5 のままです。

両ポートのボタンは合成しません。2P 限定では入力元と 2P の読取値を確認し、読取タイムアウト時には古い 2P 入力を再利用しません。物理 2P の読み値がゼロのときは PC 操作用の判定に進み、標準の割り当てと、保存・ロード・スロット 1～4 のいずれかに完全一致する入力を要求します。詳細は[設計資料](DESIGN.md)を参照してください。

### ソースとライセンス

ビルド済み EXE はプレリリースの Windows 版 ZIP に収録しています。GitHub が自動生成する Source code には含まれません。ファームウェア本体、ゲーム ROM、セーブデータは別途ご用意ください。[SD2SNES+ プロジェクト](https://github.com/ludufre/sd2snes)とは独立したツールです。パッチャー本体は [GPL-2.0-only](COPYING.txt) です。一部の試験には GPL-2.0-or-later または [GPL-3.0-or-later](licenses/GPL-3.0.txt) が適用されます。各ファイルの SPDX 表記と [GCC・MinGW-w64 のライセンス](licenses/)を参照してください。

## 免責事項

- 本プロジェクトの成果物は現状のまま提供されます。ご自身の責任でご利用ください。利用により生じたいかなる損害や不利益についても、法令で認められる範囲で、作者は一切の責任を負わず、補償も行いません。
- 十分なテストを行っていないため、不具合が残っている可能性があります。不具合をご報告いただいても、返信・調査・修正などの対応ができない場合があります。

---

# English

[Hardware tests and recovery](TEST.md#english) · [Build](BUILD.md#english) · [Design](DESIGN.md#english) · [Changelog](CHANGELOG.md#english)

## Overview

PadSelect v0.1.2 is an unofficial patcher for the SD2SNES+ v3.1 Mk.III menu. It lets you choose **which controller can save, load and switch savestate slots** globally or per game.

[Download for Windows x64](https://github.com/wakky-rta/PadSelect/releases/tag/v0.1.2) · Choose `SD2SNES-Plus31-PadSelect-v0.1.2-win64.zip` under Assets in the pre-release. The GUI is in Japanese. The EXE is unsigned and requires no installation or Python.

**If you already applied v0.1.1 to stock v3.1, no SD card update is necessary.** Patcher v0.1.2 adds a compatibility check on the PC. The menu generated from stock v3.1 is byte-identical to the one generated by v0.1.1, so the [diagnostic script](Read-PadSelect.ps1) still reports `PADSELECT_VERSION=0.1.1`.

## Motivation and background

[SD2SNES+ v3.1 offers On and Off](https://github.com/ludufre/sd2snes/blob/v3.1/snes/kvdata.a65#L221-L226) for in-game savestates. Enabling P2 input leaves P1 shortcuts active. When they overlap with gameplay, you can accidentally overwrite a practice state or load one in the middle of a run.

PadSelect lets you play on P1 and reserve savestate shortcuts for P2. Per-game settings let you keep the controls for other games unchanged.

## Quick start and usage

### Create the patch on Windows

1. Power off the console and back up the entire `sd2snes` directory and practice data. Boot a complete [SD2SNES+ v3.1](https://github.com/ludufre/sd2snes/releases/tag/v3.1) installation on a spare SD card. Prepare an untouched copy of `sd2snes/m3nu.bin` on your PC. The second character is the digit 3.
2. Extract the Windows ZIP on the PC and run `Plus31-PadSelect.exe`. Choose 「ファイルを選択…」 and select the extracted `m3nu.bin`. Check for 「公式 v3.1 と一致」 (stock v3.1 match). The GUI cannot open a firmware ZIP directly.
3. Choose 「パッチを作成…」 and select an output location on the PC. After completion, click 「出力先を開く」 and check `REPORT.txt` and `SHA256SUMS.txt`. Keep `original/sd2snes/m3nu.bin` as your backup.
4. Power off the console and copy **only `patched/sd2snes/m3nu.bin`** over `sd2snes/m3nu.bin` on the spare SD card. Keep the other files from the same release.

The input file on the PC is preserved. Discard GUI output in a folder starting with `INCOMPLETE-` and Python output that still contains `INCOMPLETE.txt`.

Do not stack patches. Use a clean original to upgrade from v0.1.0. If you tested v0.2.0-rc1, first restore the complete v3.1 installation.

### Play on P1 and reserve savestate shortcuts for P2

1. Highlight the game in the ROM browser and select **Y → Game options**. Use **X → Configuration** for global settings. A per-game setting of “Default” inherits the global value.
2. In “In-game Settings”, enable “In-game hook” and “Buttons on controller 2”.
3. In “Savestates Settings”, set “In-game savestates” to **`On: P2`** and enable “Savestate slots”. Save your changes and relaunch the game.
4. With two standard controllers and default bindings, start in slot 1. Verify that **Select + Left** on P1 leaves slot 1 selected and that the same shortcut on P2 selects slot 4. Use disposable data to test saving and loading.

| In-game savestates | P2 input disabled | P2 input enabled |
| --- | --- | --- |
| Off | Disabled | Disabled |
| On | P1 | P1 and P2 |
| On: P1 | P1 | P1 |
| On: P2 | Disabled | P2 |

The table lists eligible ports for savestate shortcuts. **P2-only mode requires automatic joypad reading.** Existing priority rules can still block P2 when P1 holds L+R, for example.

Reset, opening the in-game menu and navigating that menu are outside the port filter. To prevent accidental resets or menu activation on P1 during physical controller practice, disable both “In-game buttons” and “In-game menu”.

### Direct control from a PC

For [Savestate2snes Plus31](https://github.com/wakky-rta/Savestate2snes-Plus31) with QUsb2Snes, use the **regular SNES core on SD2SNES+ v3.1** and the [PC integration settings](TEST.md#english).

1. Keep the P2-only setup above, enable both “In-game buttons” and “In-game menu”, and enable RetroAchievements in Softcore mode. Use the default bindings and close achievement clients. Leave the sd2snes+ Link accessory disconnected.
2. Relaunch the game and close the in-game menu. Click 接続確認 in Plus31 and look for `PADSELECT_SLOT=P2SLOT01` in the diagnostic log. Enable Windows から直接操作 (direct control) and set both 保存・ロード (save/load) and 番号変更・復帰 (slot selection/return) to P2. A physical P2 controller can be unplugged if the port reads zero. There is no automatic switch to P1.
3. If you have a state in slot 4, start with **F7** to import its current buffer. **In direct mode, F9 overwrites slot 4 on the SD card.** F5 loads the selected scene and replaces your current gameplay state. After a successful operation, the previous slot number is selected again.

The [hardware test](TEST.md#english) with P2 unplugged used Mario & Wario, a mouse on P1, console patch v0.1.1 and Plus31 v0.5.1. Integration tests with Plus31 v0.5.2 used simulated hardware.

### Python CLI

Use Python 3.9 or newer. The CLI needs only the standard library. Keep `patch.py`, `delta.json` and `compat.json` together. The `check` command is read-only. Pass an existing parent directory to `--out`. You can also supply the original v3.1 firmware ZIP directly.

~~~powershell
python .\patch.py check .\sd2snes\m3nu.bin
python .\patch.py apply .\sd2snes\m3nu.bin --out .
~~~

### Testing an updated menu

For an unrecognized whole-file SHA-256, use the standalone, unmodified `m3nu.bin`. If the fixed-region checks pass, the GUI offers 「試験適用…」 and asks for confirmation before writing. The CLI requires `--try-compatible` for each operation. The second command writes a trial copy.

~~~powershell
python .\patch.py check .\sd2snes\m3nu.bin --try-compatible
python .\patch.py apply .\sd2snes\m3nu.bin --try-compatible --out .
~~~

Outputs marked `TRIAL` have unverified hardware compatibility. Corruption elsewhere or changes in companion modules could cause boot failure or data loss. First create a restoration candidate and compare its SHA-256 with the original you kept. Review the [limits of the checks](DESIGN.md#english) and test only physical controls on a spare SD card with the complete updated release and disposable saves.

### Restoring the original menu

Revert global and per-game `On: P1` / `On: P2` selections to the previous On, Off or inherited settings and save. Power off and restore the original file from backup. Without a backup, select the patched copy and choose 「原本を復元…」 in the GUI or replace the input path in this example.

~~~powershell
python .\patch.py restore .\patched\sd2snes\m3nu.bin --out .
~~~

Look for `original/sd2snes/m3nu.bin` in the new output directory. For an unverified build, use 「復元候補を作成…」 or add `--try-compatible` to `restore`. All changes outside the six patch locations remain. The patcher cannot restore settings or lost saves.

## Implementation details

### File identification and conversion

The [Windows GUI](source/win/core.hpp) and [Python CLI](patch.py) first check the file size and whole-file SHA-256.

| v3.1 file (524,288 bytes each) | SHA-256 |
| --- | --- |
| Original | `5a07494655916c7906f4513d150c70116e001853d273b3a1f61c71f0f3f8c661` |
| Patched | `472235b88225038ac00e147a6019fcfa127ea85c3cefc58e51b68d00918a2402` |

- **Unknown images** must match all [34 fixed regions](compat.json) (20,959 bytes) in a single state, either original or patched. The patcher also checks the header checksum/complement pair, `P2SLOT01` and byte sequences that could point to the added code or reserved memory. It cannot follow relocated code.
- **Applying or restoring a patch** checks the expected bytes at [six locations](delta.json) before replacing them. On v3.1, 459 bytes change value. The patcher verifies the resulting image and PC integration data, reverses the conversion in memory and compares every byte with the input. It reads back the output files to verify the writes.

### Controller handling on the console

The [console code](source/padselect.s) maps `EnableIngameSavestate` values 0, 1, 3 and 5 to Off, On, P1 only and P2 only. On successful P2-only initialization, the code writes two runtime markers and sets the enable values used by the existing firmware to 1. The setting on the SD card remains 5.

The code never combines button presses across ports. P2-only mode checks the input source and P2 reading, discarding stale P2 input on timeout. A physical P2 reading of zero leads to the PC input check, which requires the default bindings and an exact match for save, load or one of the four slot shortcuts. See the [design notes](DESIGN.md#english) for details.

### Source and licenses

The pre-release Windows ZIP includes the compiled EXE. The automatic GitHub source archives omit it. Firmware images, game ROMs and saves are excluded from both. PadSelect is independent of the [SD2SNES+ project](https://github.com/ludufre/sd2snes). The patcher is licensed under [GPL-2.0-only](COPYING.txt). Some tests use GPL-2.0-or-later or [GPL-3.0-or-later](licenses/GPL-3.0.txt). See the SPDX identifiers in individual files and the [GCC and MinGW-w64 notices](licenses/).

## Disclaimer

- This project is provided “as is”. Use it at your own risk. To the extent permitted by applicable law, the author accepts no liability and provides no compensation for any damage, loss or other adverse consequences arising from its use.
- Testing has been limited, and bugs may remain. The author may be unable to respond to bug reports, investigate issues or provide fixes.
