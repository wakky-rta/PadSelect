# PadSelect v0.1.2 の検証と復旧

[English](#english) · [導入](README.md) · [ビルドと自動試験](BUILD.md)

## 確認できた範囲

| 対象 | 結果と制約 |
| --- | --- |
| パッチャー v0.1.2 | 公式 v3.1 の処理結果は v0.1.1 と全バイト一致。C++ 共通処理は Linux で88項目合格。Python と C++ は310例で判定一致（受理10、拒否300）。Windows x64 版の再ビルドでハッシュが一致。公開時に GitHub Actions の Windows 環境で共通処理、GUI の起動・応答・終了を検査。画面でのファイル選択やボタン操作は試験外 |
| 未確認版への試験適用 | v3.1 の表示文字列を変えた2例で、変更を維持して適用・復元できた。保護する34範囲内の変更例と、6か所の部分適用全62通りは拒否。新しい公式ファームウェアでの実機試験は未実施 |
| PC 版 v0.5.2 との模擬試験 | 2P の読み値をゼロに固定した864通り、模擬サーバーを使った通信試験113件（v0.1.0 の比較を含む）、読み取り診断82件が合格。USB と SD の実機動作は試験外 |
| 『マリオとワリオ』実機 | Mk.III、公式 v3.1、実機側 v0.1.1、1P マウス、2P 未接続、Savestate2snes Plus31 v0.5.1。F7・F9・F5 を各1回実施し、いずれも1番に復帰。保存した場面、映像、音声、マウス操作も正常。PC 版 v0.5.2、連続ロード、他の開始番号はこの実機結果に含まない |
| 『ドンキーコングカントリー』実機 | 旧版で2Pの保存・ロード・番号変更と、1P単独での不発動を確認。実機側 v0.1.1 での再試験と同時入力の網羅は未実施。1P の押し方によっては2P入力が通らない場合がある |

## 試験前の準備

1. 本体の電源を切り、SD の `sd2snes` 一式と PC の練習データを退避します。予備 SD に同じ版の未加工の配布物一式と、上書きしてよいテストデータを用意し、起動と操作を確認します。
2. PC 上で適用し、`REPORT.txt` の入力・出力 SHA-256 を確認します。**未確認版**は `TRIAL` 出力から「復元候補を作成…」を実行し、候補の SHA-256 が保管した原本と一致することを確認します。照合失敗や未完了の出力は使いません。
3. 電源を切り、予備 SD の `sd2snes/m3nu.bin` のみを差し替えて出力と照合します。全体・ゲーム別の選択肢と再起動後の設定保持を確認します。未確認版では物理パッドの試験に留めます。試験適用の成功や `P2SLOT01` の表示だけでは付属モジュールや PC 連携の互換性は分かりません。

## ゲーム別の試験設定

| 設定 | ドンキーコングカントリー | マリオとワリオ（公式 v3.1 専用） |
| --- | --- | --- |
| 入力機器 | 通常パッド2台 | 1P マウス、電源投入前から2P未接続 |
| ゲーム中フック／2Pコントローラーでも操作／ステートスロット | すべて ON | すべて ON |
| ゲーム中のステートセーブ | `ON: 2P` | `ON: 2P` |
| ゲーム中のボタン操作／ゲーム中メニュー | 両方 OFF | 両方 ON、試験中はメニューを閉じる |
| 保存／ロード | X＋R／X＋L（試験時の割り当て） | 標準の Start＋R／Start＋L |
| RetroAchievements | 物理試験の条件に含めない | ON、Hardcore OFF、実績ホスト切断 |

**物理パッド**ではゲームを起動し直し、Select＋上／右／下／左で1／2／3／4番を選びます。1番から1Pで Select＋左を試して番号が変わらず、2Pで同じ操作をすると4番になることを確認します。画面に番号が出ない場合、公式 v3.1 では下記の読み取り診断で前後の選択番号を比較できます。4番に上書き可能なステートを用意し、保存・ロードも1Pでは発動せず2Pでのみ発動することを確認します。

ポート指定の対象は保存・ロード・番号変更です。ボタン操作やメニューを有効にすると、リセットやメニュー呼び出しは1Pでも発動し得ます。

## 2P 未接続での PC 連携（公式 v3.1、通常 SNES コア）

1. 1番と4番に練習用ステートを用意します。ゲーム一覧で Y →「セーブ」→「ステート」の1番 →「開始時に使う」を選びます。配線を変える前に電源を切ります。
2. 上表のマウス構成で起動し、ゲームが進む状態で実機から手を離します。QUsb2Snes に1台だけ接続し、他の USB 操作ツールを終了します。
3. 任意で PowerShell 7 から `pwsh -NoProfile -File ./Read-PadSelect.ps1` を実行します。目安は `PADSELECT_VERSION=0.1.1`、`PADSELECT_SLOT=P2SLOT01`、`STATE_PORT=2P`、`REQ=0000`、`PAD2=0000`、`PC_2P_SETTINGS=MATCH` です。2P のゼロ値は無操作のパッドでも同じです。初期化中は待って再診断し、2P がゼロに戻らない場合は中止します。
4. 診断終了後、Savestate2snes Plus31 でゲームとカテゴリを選び、「接続確認」で `#1` と `P2SLOT01` を確認します。「Windows から直接操作」を ON、「保存・ロード」「番号変更・復帰」を両方 2P にします。標準の番号変更キーは Select＋方向、メニューキーは L＋R＋Y＋左です。各操作の完了まで実機には触れません。

| 順序 | 操作と期待結果 |
| --- | --- |
| 1. F7 | 既存の4番を PC に取り込み、320 KiB の照合と1番への復帰を確認。SD のステートを上書きせず、場面もロードしない |
| 2. F9 | **SD の4番が上書きされる。** 許容できる場合のみ場面 A を保存し、PC への取り込み後に名前を付ける。取り込み失敗時も上書きは戻らない |
| 3. F5 | 別の場面に進み、PC で A を選んでロード。現在のプレイ状況は失われる。A の映像・スプライト、BGM・効果音、マウス操作を確認 |

各回で `RESTORE_RESULT=PASS`、`DIRECT_RESULT=PASS` と選択番号1を確認します。復帰するのは選択番号です。F5 の後は A の場面が続きます。

## 停止・復旧

- 版不一致、`STOP`、`PARTIAL` では再試行せず、現在番号と処理状況を確認します。転送中断後の手動ロードは避け、通信と SD 処理の終了を確認してからゲームを起動し直します。中断記録は残します。
- 異常時は処理終了後に電源を切り、元の SD に戻します。同じ SD で公式版に戻す場合は、先に全体・ゲーム別のポート限定設定を以前の ON／OFF／継承に戻して保存し、電源を切って原本を戻します。起動できない場合は原本と `config.yml`、変更したゲームの設定もバックアップから復元します。新しいセーブを上書きしないようにします。

---

# English

[Setup](README.md#english) · [Build and automated tests](BUILD.md#english)

## What was tested

| Target | Results and limits |
| --- | --- |
| Patcher v0.1.2 | Stock v3.1 produces byte-identical output to v0.1.1. The shared C++ code passed 88 checks on Linux. Python and C++ agreed on 310 cases (10 accepted, 300 rejected). Repeated Windows x64 builds had matching hashes. The release workflow tests the core on Windows and checks GUI startup, responsiveness and shutdown. File dialogs and interactive button sequences remain untested. |
| Trial mode | Two v3.1 samples with edited display strings retained those edits through patching and restoration. Tested mutations in all 34 protected regions and all 62 partial subsets of the six edits were rejected. No newer official firmware was tested on hardware. |
| Simulations with PC v0.5.2 | Passed 864 cases with a zero P2 reading, 113 simulated server integration tests including the v0.1.0 comparison, and 82 separate read-only diagnostic cases. No physical USB or SD I/O was tested. |
| Mario & Wario on hardware | Mk.III, stock v3.1 with the v0.1.1 console patch, P1 mouse, P2 unplugged and Savestate2snes Plus31 v0.5.1. F7, F9 and F5 each returned to slot 1 in one run each. The restored scene, graphics, audio and mouse were correct. This result excludes PC v0.5.2, repeated loads and other starting slots. |
| Donkey Kong Country on hardware | An earlier patch accepted P2 saves, loads and slot changes and ignored P1 alone. The v0.1.1 console patch and the full simultaneous-input matrix still need hardware testing for this game. Some held P1 combinations can block P2. |

## Prepare a test card

1. Power off. Back up the entire `sd2snes` folder and PC practice data. On a spare SD card, check boot and controls with a complete, unmodified copy of the target release and disposable data.
2. Patch on the PC and check both SHA-256 values in `REPORT.txt`. **For an unverified build**, restore a candidate from the `TRIAL` output and compare its SHA-256 with the retained original. Stop on mismatch or incomplete output.
3. With power off, replace only `sd2snes/m3nu.bin` on the spare card and verify it against the output. Check global and per-game choices and persistence after restarting. Limit unverified builds to physical pad tests. A successful trial or a `P2SLOT01` marker cannot establish compatibility with other modules or PC software.

## Per-game settings

| Setting | Donkey Kong Country | Mario & Wario (stock v3.1 only) |
| --- | --- | --- |
| Controllers | Two standard pads | P1 mouse, P2 unplugged before power-on |
| In-game hook, P2 controls, state slots | All ON | All ON |
| In-game savestates | `ON: 2P` | `ON: 2P` |
| In-game buttons and menu | Both OFF | Both ON, menu closed during tests |
| Save / load | X+R / X+L in the tested setup | Default Start+R / Start+L |
| RetroAchievements | No requirement for the physical test | ON, Hardcore OFF, achievement host disconnected |

**Physical pads.** Relaunch the game. Select plus Up, Right, Down or Left selects slots 1, 2, 3 or 4. From slot 1, Select+Left on P1 should leave slot 1 selected. Repeat on P2 and expect slot 4. If the slot is invisible on stock v3.1, compare the read-only diagnostic below before and after the input. With disposable data in slot 4, check that only P2 can save and load.

Port selection covers saving, loading and slot changes. Enabling in-game buttons or the menu can still allow P1 to reset or open the menu.

## PC control with P2 unplugged (stock v3.1, standard SNES core)

1. Prepare disposable states in slots 1 and 4. Highlight the game, press Y and choose セーブ → ステート → slot 1 → 開始時に使う. Power off before changing connections.
2. Boot with the mouse setup above. Let the game run without touching the controls. Connect one device to QUsb2Snes and close competing USB clients.
3. Optionally run `pwsh -NoProfile -File ./Read-PadSelect.ps1` with PowerShell 7. Look for `PADSELECT_VERSION=0.1.1`, `PADSELECT_SLOT=P2SLOT01`, `STATE_PORT=2P`, `REQ=0000`, `PAD2=0000` and `PC_2P_SETTINGS=MATCH`. An idle connected pad also reads zero. Wait and check again during initialization. Stop if P2 stays nonzero.
4. After the diagnostic exits, choose the game and category in Savestate2snes Plus31. Check for `#1` and `P2SLOT01` in the connection check. Enable Windows direct control and set both save/load and slot selection/return to 2P. Use the default Select+direction for slots and L+R+Y+Left for the menu. Leave the console controls untouched until each operation finishes.

| Order | Action and expected result |
| --- | --- |
| 1. F7 | Capture existing slot 4 on the PC. Verify 320 KiB and return to slot 1. No SD state is overwritten and no scene is loaded. |
| 2. F9 | **Overwrites slot 4 on the SD card.** Only if acceptable, save scene A and name it after capture. A failed PC capture does not undo the overwrite. |
| 3. F5 | Move to a different scene, select A on the PC and load it. This replaces current play. Check the scene, sprites, music, sound effects and mouse controls. |

Expect `RESTORE_RESULT=PASS`, `DIRECT_RESULT=PASS` and slot 1 after each operation. Return restores the slot selection. Scene A remains active after F5.

## Stop and recover

- On a version mismatch, `STOP` or `PARTIAL`, check the selected slot and operation status before any retry. Avoid manual loads after interrupted transfers. Wait for communication and SD activity to finish, relaunch the game and keep the interruption record.
- If something goes wrong, wait for activity to finish, power off and use the original SD card. To revert the same card to stock, first save the previous global and per-game ON/OFF/inherit settings. Power off and put the original file back. If the system cannot boot, also restore `config.yml` and any changed game settings from backup. Preserve newer saves.
