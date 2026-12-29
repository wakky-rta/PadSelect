# PadSelect の設計

[English](#english)

パッチャー **v0.1.2** は PC 上の互換判定を拡張した版です。SD2SNES+ v3.1 の Mk.III 用 `sd2snes/m3nu.bin` から作る実機用パッチは **v0.1.1** と同一です。MCU、言語ファイル、付属モジュールは変更しません。

## 判定と変換

1. 524,288 バイトのファイル全体の SHA-256 で v3.1 の原本と v0.1.1 適用済みを識別します。既知の v0.1.0 と v0.2.0-rc1 は試験適用でも拒否します。
2. 未確認版の単体ファイルは、設定、入力、ステート処理、分岐先、追加領域など固定位置の 34 範囲（計 20,959 バイト）を照合します。全範囲の SHA-256 が適用前か適用後のどちらか一方の組と一致する必要があります。位置が変わった処理は追跡しません。[範囲の定義](source/make_profile.py)と[照合データ](compat.json)の終了位置は範囲に含みません。
3. 未確認版ではヘッダーのチェックサムと補数の関係、`P2SLOT01` の位置と個数、追加領域や実行時の予約バイトを指す可能性のある 3 バイト列も検査します。試験出力には利用者の明示的な指定が必要です。
4. [差分](delta.json)の各変更前の値を確認し、変換後の判定、PC 連携情報、逆変換後の全バイト一致、書き込み後の再読込を検査します。未確認版の復元候補には、次の 6 か所以外の変更が残ります。

照合範囲外の破損、間接参照、他モジュールによる RAM の用途変更は検出しきれません。偶然同じバイト列があっても拒否する場合があります。試験適用の合格だけでは実機や PC ツールとの互換性を保証できません。

## 変更する 6 か所

位置はファイル先頭からの 16 進オフセットです。v3.1 で値が変わるのは合計 459 バイトです。[実機側のソース](source/padselect.s)と[差分生成処理](source/rebuild.py)を参照してください。

| 位置 | バイト数 | 役割 |
| --- | ---: | --- |
| `0x0A431` | 3 | 設定値と既存の表示名を対応付ける表を参照 |
| `0x0B22A` | 4 | 初期化を呼び出し、元の 16 ビット読出し結果を返す |
| `0x0B3A0` | 4 | メニューと NMI コマンドの判定後にステート操作の許可を判定 |
| `0x1C675` | 3 | パッド読取の時間切れ時に 2P 限定で古い入力の再利用を防止 |
| `0x1C6A8` | 4 | 両パッドが同時に操作されたときに入力元を選択 |
| `0x1F500` | 472 | `C1:F500–C1:F6D7` に設定表、連携情報、処理本体を配置 |

## 設定と入力元

`EnableIngameSavestate` は全体設定をゲーム別に上書きできます。個別キーの省略と `-1` は継承です。有効な値は既存の下位ビット判定に合わせて奇数にしています。

| 値 | 表示 | セーブ、ロード、スロット変更を受け付けるポート |
| ---: | --- | --- |
| 0 | OFF | なし |
| 1 | ON | 標準動作。1P に加えて `EnableIngamePad2` が有効なら 2P も対象 |
| 3 | ON: 1P | 1P のみ |
| 5 | ON: 2P | `EnableIngamePad2` が有効なら 2P のみ。無効なら両方とも不可 |

両ポートのボタンを合成しません。1P の L＋R など既存の優先条件によって、2P 入力が選ばれない場合があります。リセットやゲーム中メニューの呼び出しにはこのポート制限が及びません。

## PC 連携仕様

- Savestate2snes Plus31 は `C1:F516` の識別子 `P2SLOT01` とスロット 1～4 のリトルエンディアンの 16 ビット値、`C0:B22A` の初期化呼出し `22 26 F5 C1` を照合します。初期化処理は 16 バイトの連携情報の直後、`C1:F526` から始まります。
- 2P 限定の初期化時、`FF:01A3` と `FE:1012` がともに 5、`FF:02D3` が 1、`FF:01B8` が 0 なら、実行時の目印 `FF:01B8=A5` と `FF:023F=02` を書いてから、先頭 2 つの値を 1 にします。SD と MCU の設定値は 5 のままです。目印が両方とも失われると通常の ON と区別できません。
- 2P 限定での PC 入力は、両方の目印、2P 有効、自動パッド読取、入力元が 2P（`FF:07E2=0001`）、物理 2P の値がゼロ（`FF:07E4=0000`）のときに判定します。ゼロだけでは未接続と無操作を区別できません。
- PC 経由では標準割り当て（保存 `1010`、ロード `1020`、スロット修飾キー `2000`）を要求します。入力値 `FE:1008` は保存 `1010`、ロード `1020`、スロット 1～4 の順に `2800`、`2100`、`2400`、`2200` のいずれかと完全一致する必要があります。値はすべて 16 進数です。

---

# English

## PadSelect design

Patcher **v0.1.2** extends compatibility checks on the PC. It produces the same **v0.1.1** console patch for the SD2SNES+ v3.1 Mk.III `sd2snes/m3nu.bin`. It leaves the MCU, language files and companion modules unchanged.

## Identification and conversion

1. The SHA-256 of the entire 524,288-byte file identifies the stock v3.1 and patched v0.1.1 images. Known v0.1.0 and v0.2.0-rc1 images are rejected even in trial mode.
2. For an unrecognized standalone image, the patcher checks 34 fixed ranges totaling 20,959 bytes. They cover settings, input, state handling, branch targets and space for the added code. All range hashes must match one complete set, either original or patched. The patcher does not follow relocated code. Both the [range definitions](source/make_profile.py) and the [hash table](compat.json) use exclusive end offsets.
3. Trial checks also cover the header checksum and complement pair, the location and count of `P2SLOT01`, and three-byte patterns that could reference the added code or reserved runtime bytes. Trial output requires explicit consent.
4. The patcher verifies each expected byte sequence in the [delta](delta.json), checks the resulting image and PC interface, reverses the conversion for a byte-for-byte comparison and reads back the written files. A trial restoration retains changes outside the six sites below.

The checks can miss corruption outside the covered regions, indirect references or changes to RAM usage by other modules. Coincidental byte patterns can cause rejection. Passing the trial checks does not establish console or PC client compatibility.

## Six patch sites

Offsets are hexadecimal from the start of the file. A total of 459 bytes change in v3.1. See the [console code](source/padselect.s) and [delta generator](source/rebuild.py).

| Offset | Bytes | Purpose |
| --- | ---: | --- |
| `0x0A431` | 3 | Point to the table mapping setting values to existing display strings |
| `0x0B22A` | 4 | Call initialization and return the original 16-bit read result |
| `0x0B3A0` | 4 | Gate state shortcuts after menu and NMI command checks |
| `0x1C675` | 3 | Prevent stale P2 input on a controller read timeout in P2-only mode |
| `0x1C6A8` | 4 | Select the input source when both controllers are active |
| `0x1F500` | 472 | Store the settings table, PC interface and routines at `C1:F500–C1:F6D7` |

## Settings and input selection

A per-game `EnableIngameSavestate` overrides the global value. Omitting the game key or setting it to `-1` selects inheritance. Enabled values are odd to preserve the original low-bit test.

| Value | Label | Ports accepted for save, load and slot selection |
| ---: | --- | --- |
| 0 | Off | None |
| 1 | On | Stock behavior. P1 and, if `EnableIngamePad2` is enabled, P2 |
| 3 | On: P1 | P1 only |
| 5 | On: P2 | P2 only if `EnableIngamePad2` is enabled. Otherwise neither port |

The patch never combines buttons across ports. Existing priorities such as P1 holding L+R can prevent P2 selection. The port restriction does not cover reset or opening the in-game menu.

## PC interface

- Savestate2snes Plus31 checks the `P2SLOT01` identifier at `C1:F516`, the four little-endian 16-bit slot values that follow and the initialization call `22 26 F5 C1` at `C0:B22A`. Initialization starts at `C1:F526`, immediately after the 16-byte interface table.
- P2-only initialization requires both `FF:01A3` and `FE:1012` to be 5, `FF:02D3` to be 1 and `FF:01B8` to be 0. It writes runtime markers `FF:01B8=A5` and `FF:023F=02` before setting the first two values to 1. The SD and MCU settings stay at 5. Losing both markers makes this mode indistinguishable from ordinary On.
- The P2-only PC path requires both markers, P2 enabled, automatic controller reading, P2 as the selected source (`FF:07E2=0001`) and a zero physical P2 sample (`FF:07E4=0000`). Zero alone cannot distinguish an idle controller from an empty port.
- The PC path requires the standard bindings for save (`1010`), load (`1020`) and the slot modifier (`2000`). The input at `FE:1008` must match exactly one of save `1010`, load `1020` or slots 1–4 in order, `2800`, `2100`, `2400`, `2200`. All input values are hexadecimal.
