# PadSelect の変更履歴

[English](#english) · [使い方](README.md)

## v0.1.2　2026年12月30日

- 全体の SHA-256 が未知のメニューに対し、固定位置の34範囲や追加領域の使用状況を検査する機能を追加しました。合格した場合だけ GUI の確認画面または CLI の `--try-compatible` で試験適用できます。
- 試験出力のフォルダーに `TRIAL` を付け、復元時はパッチ部分だけを戻した候補と明記しました。公式配布 ZIP の直接入力は v3.1 に限定しています。
- 実機側のパッチは v0.1.1 と同一です。公式 v3.1 で適用済みの場合、SD カードの更新は不要です。

## v0.1.1

- `P2SLOT01` を追加し、Savestate2snes Plus31 から 2P 経由で1～4番を選択し、処理後に元の番号へ戻せるようにしました。2P 未接続で端子の値がゼロの場合にも対応します。
- 物理コントローラーのポート設定を維持し、読み取り専用の診断で連携情報を確認できるようにしました。

## v0.1.0

- Mk.III の `m3nu.bin` に、保存・ロード・スロット変更を 1P または 2P に制限する全体設定・ゲーム別設定を追加しました。

---

# English

## PadSelect changelog

[Usage](README.md#english)

### v0.1.2 · 2026-12-30

- Menus with an unknown whole-file SHA-256 can be checked against 34 fixed regions and other constraints, including potential use of the added code area. Trial output requires successful checks and explicit GUI confirmation or the CLI flag `--try-compatible`.
- Trial output directories carry a `TRIAL` marker. Restoring such a file produces a candidate with only the patch edits reversed. Direct firmware ZIP input is limited to the original v3.1 release.
- The console patch remains at v0.1.1. Existing patched v3.1 installations need no SD card changes.

### v0.1.1

- Added `P2SLOT01` so Savestate2snes Plus31 can select slots 1 through 4 via P2 and restore the previous number afterwards. An unplugged P2 is supported when the port reads zero.
- Preserved physical controller settings and made integration information available through the read-only diagnostic.

### v0.1.0

- Added global and per-game choices to restrict save, load and slot switching to P1 or P2 in the Mk.III `m3nu.bin` menu.
