# PadSelect v0.1.2

[English](#english) · [実機試験と復旧](TEST.md) · [ビルド](BUILD.md) · [設計](DESIGN.md) · [変更履歴](CHANGELOG.md)

SD2SNES+ v3.1 の Mk.III 用メニューに、**ステートの保存・ロード・スロット変更を受け付けるコントローラー**を選ぶ設定を追加する非公式パッチャーです。ゲーム中の操作とショートカットが重なるときに、1P をゲーム専用、2P をステート操作用に分けて練習できます。全体設定とゲーム別設定の両方に対応します。

**[Windows x64 版をダウンロード](https://github.com/wakky-rta/PadSelect/releases/tag/v0.1.2)** · プレリリースの Assets から `SD2SNES-Plus31-PadSelect-v0.1.2-win64.zip` を選びます。PC 上に展開し、`Plus31-PadSelect.exe` を起動してください。インストールと Python は不要です。EXE は未署名です。

**v0.1.1 を適用済みの方は、そのまま使えます。** v0.1.2 では PC 上のパッチャーに、更新されたメニューを調べて試験適用する機能を追加しました。公式 v3.1 から生成するファイルは従来と同一で、実機の診断表示も `PADSELECT_VERSION=0.1.1` のままです。

## 設定の選び方

「ゲーム中フック」を ON にし、全体設定または対象ゲームの「ゲーム中のステートセーブ」を選びます。番号を切り替える場合は「ステートスロット」も ON にします。設定後はゲームを起動し直します。

| ゲーム中のステートセーブ | 「2Pコントローラーでも操作」が OFF | 同設定が ON |
| --- | --- | --- |
| OFF | 無効 | 無効 |
| ON | 1P | 1P と 2P |
| ON: 1P | 1P | 1P |
| ON: 2P | 無効 | 2P |

**1P でリセットやメニューも誤って呼び出したくない場合**は、物理パッドで遊ぶゲームの「ゲーム中のボタン操作」と「ゲーム中メニュー」を両方 OFF にします。この2機能はポート指定の対象外です。メニュー内の操作も従来どおりです。1P が L＋R を押している場合など、既存の入力優先順位により 2P の操作が通らないことがあります。

## 導入

1. 本体の電源を切り、SD の `sd2snes` フォルダー全体と練習データをバックアップします。予備 SD で [SD2SNES+ v3.1](https://github.com/ludufre/sd2snes/releases/tag/v3.1) 一式の起動を確認し、PC に未加工の `sd2snes/m3nu.bin` を用意します。ファイル名の2文字目は数字の 3 です。
2. 配布 ZIP の Windows 版、[自分でビルドした版](BUILD.md)、または下記の Python 版を使用します。`Plus31-PadSelect.exe` では「ファイルを選択…」で原本を確認し、「パッチを作成…」で PC 上の出力先を選びます。入力ファイルは上書きされません。
3. 完了した新規フォルダーで `REPORT.txt` と `SHA256SUMS.txt` を確認します。`original/sd2snes/m3nu.bin` は原本の控えです。`INCOMPLETE-` で始まるフォルダーや `INCOMPLETE.txt` の残る出力は使わないでください。
4. 電源を切った状態で、**`patched/sd2snes/m3nu.bin` だけ**を予備 SD の同じ位置にコピーします。他のファイルは同じ版のまま使います。まずはゲーム別に設定して、[操作と復旧手順](TEST.md)を確認してください。

既存パッチへの重ね掛けはできません。v0.1.0 からの更新にも未加工の原本を使います。v0.2.0-rc1 を試した場合は先に v3.1 一式を戻してください。

### Python 版

Python 3.9 以上の標準ライブラリで動作します。`patch.py`、`delta.json`、`compat.json` を同じフォルダーに置いて実行します。`check` は読み取り専用です。`--out` には既存の親フォルダーを指定します。公式 v3.1 の配布 ZIP はそのまま入力できます。

~~~powershell
python .\patch.py check .\sd2snes\m3nu.bin
python .\patch.py apply .\sd2snes\m3nu.bin --out .
~~~

| v3.1 の照合対象（各 524,288 バイト） | SHA-256 |
| --- | --- |
| 原本 | `5a07494655916c7906f4513d150c70116e001853d273b3a1f61c71f0f3f8c661` |
| 適用後 | `472235b88225038ac00e147a6019fcfa127ea85c3cefc58e51b68d00918a2402` |

## 更新されたメニューを試す場合

全体の SHA-256 が未知の版では、未加工の `m3nu.bin` 単体を使います。サイズ、固定位置の34範囲（計20,959バイト）、追加領域への参照などの検査をすべて通った場合のみ、GUI の「試験適用…」を選んで確認できます。Python 版は操作ごとに `--try-compatible` が必要です。次の2行目を実行すると試験用コピーを作成します。

~~~powershell
python .\patch.py check .\sd2snes\m3nu.bin --try-compatible
python .\patch.py apply .\sd2snes\m3nu.bin --try-compatible --out .
~~~

`TRIAL` の付いた出力は実機互換性が未確認です。処理の移動には追従しません。検査範囲外の破損や付属モジュールの変更で、起動不能やデータ消失が起こり得ます。更新版一式を入れた予備 SD とテスト用のセーブを使い、[検査の限界](DESIGN.md)を確認してください。

## PC からのステート操作

[Savestate2snes Plus31](https://github.com/wakky-rta/Savestate2snes-Plus31) と QUsb2Snes を使う場合は、**公式 v3.1 の通常 SNES コア**で [PC 連携用の設定](TEST.md)に切り替えます。ゲーム中のボタン操作とゲーム中メニューを ON、RetroAchievements を ON、Hardcore を OFF にします。標準のキー割り当てと自動パッド読取が必要です。

`ON: 2P` と「2Pコントローラーでも操作」ON で、`P2SLOT01` 対応の PC 版が2P経由で4番を使い、処理後に元の選択番号へ戻します。端子の読み値が無入力なら物理2Pが未接続でも利用できます。1P への自動切替はありません。**F9 は SD の4番を上書きします。** 初めは既存の4番を取り込む F7 で確認してください。

## 元に戻す

全体とゲーム別の `ON: 1P` / `ON: 2P` を以前の ON、OFF または継承に戻して保存し、電源を切って控えの原本に戻します。原本がない場合はGUI で適用済みのコピーを選択して「原本を復元…」を押すか、以下の例の入力先を実際のパスに置き換えます。

~~~powershell
python .\patch.py restore .\patched\sd2snes\m3nu.bin --out .
~~~

未確認版では GUI で「復元候補を作成…」を選ぶか、CLI の `restore` に `--try-compatible` を追加します。パッチの6か所以外の変更はそのまま残ります。設定や失われたセーブは復元されません。

## ソースとライセンス

ビルド済み EXE はプレリリースの Windows 版 ZIP に収録しています。GitHub が自動生成する Source code には含まれません。ファームウェア本体、ゲーム ROM、セーブデータは別途ご用意ください。[SD2SNES+ プロジェクト](https://github.com/ludufre/sd2snes)とは独立したツールです。パッチャー本体は [GPL-2.0-only](COPYING.txt) です。一部の試験には GPL-2.0-or-later または [GPL-3.0-or-later](licenses/GPL-3.0.txt) が適用されます。各ファイルの SPDX 表記と [GCC・MinGW-w64 のライセンス](licenses/)を参照してください。

---

# English

## PadSelect v0.1.2

[Hardware tests and recovery](TEST.md#english) · [Build](BUILD.md#english) · [Design](DESIGN.md#english) · [Changelog](CHANGELOG.md#english)

PadSelect is an unofficial patcher for the SD2SNES+ v3.1 Mk.III menu. It lets you choose **which controller can save, load and switch savestate slots** globally or per game. If the shortcuts overlap with normal play, you can keep P1 for gameplay and use P2 for savestates.

**[Download for Windows x64](https://github.com/wakky-rta/PadSelect/releases/tag/v0.1.2)** · Choose `SD2SNES-Plus31-PadSelect-v0.1.2-win64.zip` under Assets in the pre-release. Extract it on your PC and open `Plus31-PadSelect.exe`. The GUI is in Japanese. No installation or Python is required. The EXE is unsigned.

**If you already use v0.1.1, no SD card update is necessary.** Patcher v0.1.2 adds an opt-in compatibility check for updated menus. For stock v3.1 the generated menu is byte-identical to the previous one. The diagnostic still reports `PADSELECT_VERSION=0.1.1`.

## Choosing the controller

Enable the in-game hook. Choose the in-game savestate setting globally or for a single game. Enable state slots if you want to change slots, then restart the game.

| In-game savestates | P2 input disabled | P2 input enabled |
| --- | --- | --- |
| Off | Disabled | Disabled |
| On | P1 | P1 and P2 |
| On: P1 | P1 | P1 |
| On: P2 | Disabled | P2 |

**To prevent P1 from accidentally resetting the game or opening the menu**, disable both general in-game button shortcuts and the in-game menu for that game when using physical controllers. Those functions are outside the port filter. Navigation inside the menu stays the same. Existing input priority rules can still block P2, for example when P1 holds L+R.

## Installation

1. Power off the console and back up the entire `sd2snes` directory and practice data. Boot a complete [SD2SNES+ v3.1](https://github.com/ludufre/sd2snes/releases/tag/v3.1) installation on a spare SD card. Prepare an untouched copy of `sd2snes/m3nu.bin` on your PC. The second character is the digit 3.
2. Use the packaged Windows version, [build the GUI](BUILD.md#english) or run the Python commands below. In `Plus31-PadSelect.exe`, use 「ファイルを選択…」 to inspect the input and 「パッチを作成…」 to select an output location on the PC. The input file is preserved.
3. Check `REPORT.txt` and `SHA256SUMS.txt` in the new output directory. Keep `original/sd2snes/m3nu.bin` as your backup. Discard outputs with an `INCOMPLETE-` directory prefix or a remaining `INCOMPLETE.txt` marker.
4. With the console off, copy **only `patched/sd2snes/m3nu.bin`** over the corresponding file on the spare SD card, keeping the other files from the same release. Start with per-game settings and follow the [test and recovery instructions](TEST.md#english).

Do not stack patches. Use a clean original to upgrade from v0.1.0. If you tested v0.2.0-rc1, first restore the complete v3.1 installation.

### Python CLI

Use Python 3.9 or newer. The CLI needs only the standard library. Keep `patch.py`, `delta.json` and `compat.json` together. The `check` command is read-only. Pass an existing parent directory to `--out`. You can also supply the original v3.1 firmware ZIP directly.

~~~powershell
python .\patch.py check .\sd2snes\m3nu.bin
python .\patch.py apply .\sd2snes\m3nu.bin --out .
~~~

| v3.1 file (524,288 bytes each) | SHA-256 |
| --- | --- |
| Original | `5a07494655916c7906f4513d150c70116e001853d273b3a1f61c71f0f3f8c661` |
| Patched | `472235b88225038ac00e147a6019fcfa127ea85c3cefc58e51b68d00918a2402` |

## Testing an updated menu

For an unrecognized whole-file SHA-256, use the standalone, unmodified `m3nu.bin`. The GUI offers 「試験適用…」 with a confirmation prompt only if the size, 34 fixed regions (20,959 bytes), references to the added code area and other checks pass. In the CLI, opt in with `--try-compatible` for each operation. The second command writes a trial copy.

~~~powershell
python .\patch.py check .\sd2snes\m3nu.bin --try-compatible
python .\patch.py apply .\sd2snes\m3nu.bin --try-compatible --out .
~~~

Outputs marked `TRIAL` have unverified hardware compatibility. The patcher cannot follow relocated code. Corruption elsewhere or changes in companion modules could cause boot failure or data loss. Use a spare SD card with the complete updated release and disposable saves. Review the [limits of the checks](DESIGN.md#english).

## Controlling savestates from a PC

For [Savestate2snes Plus31](https://github.com/wakky-rta/Savestate2snes-Plus31) with QUsb2Snes, use the **regular SNES core on v3.1** and the [PC integration settings](TEST.md#english). Enable general in-game button shortcuts, the in-game menu and RetroAchievements. Disable Hardcore. Use the default bindings and a game that supports automatic joypad reading.

With `On: P2` and P2 input enabled, a `P2SLOT01`-aware client uses slot 4 via P2 and restores the original slot number afterwards. P2 can be unplugged if the port reads zero. There is no automatic switch to P1. **F9 overwrites slot 4 on the SD card.** Start with F7 to import an existing slot 4.

## Restoring the original menu

Revert global and per-game `On: P1` / `On: P2` selections to the previous On, Off or inherited settings and save. Power off and restore the original file from backup. Without a backup, select the patched copy and choose 「原本を復元…」 in the GUI or replace the input path in this example.

~~~powershell
python .\patch.py restore .\patched\sd2snes\m3nu.bin --out .
~~~

For an unverified build, use 「復元候補を作成…」 or add `--try-compatible` to `restore`. All changes outside the six patch locations remain. The patcher cannot restore settings or lost saves.

## Source and licenses

The pre-release Windows ZIP includes the compiled EXE. The automatic GitHub source archives omit it. Firmware images, game ROMs and saves are excluded from both. PadSelect is independent of the [SD2SNES+ project](https://github.com/ludufre/sd2snes). The patcher is licensed under [GPL-2.0-only](COPYING.txt). Some tests use GPL-2.0-or-later or [GPL-3.0-or-later](licenses/GPL-3.0.txt). See the SPDX identifiers in individual files and the [GCC and MinGW-w64 notices](licenses/).
