## PadSelect v0.1.2 プレリリース

SD2SNES+ v3.1 の Mk.III 用メニューで、ステートの保存・ロード・スロット変更を受け付けるコントローラーを選べる非公式パッチャーです。例えば、1P でゲームをプレイし、2P でステートを操作できます。

**Windows x64 版は Assets の `SD2SNES-Plus31-PadSelect-v0.1.2-win64.zip` です。** ZIP を PC に展開し、`Plus31-PadSelect.exe` を起動してください。EXE は未署名です。Python 版、ソース、説明書とライセンスを同梱しています。ZIP の SHA-256 は `SHA256SUMS.txt` で確認できます。

- **公式 v3.1 に v0.1.1 を適用済みの場合、再適用は不要です。** 実機の診断は引き続き `0.1.1` と `P2SLOT01` を表示します。
- v0.1.2 では未知の `m3nu.bin` の試験適用を追加しました。固定位置の34範囲などを照合し、合格した場合に限り「試験適用…」を選べます。更新版での実機互換性は未確認です。
- ファームウェア本体は含みません。[公式 v3.1](https://github.com/ludufre/sd2snes/releases/tag/v3.1) を用意し、SD カードとセーブデータをバックアップしてから予備 SD でお試しください。リセットやゲーム中メニューの呼び出しはポート指定の対象外です。

[導入と設定](https://github.com/wakky-rta/PadSelect/blob/v0.1.2/README.md) · [実機試験と復旧](https://github.com/wakky-rta/PadSelect/blob/v0.1.2/TEST.md) · [変更履歴](https://github.com/wakky-rta/PadSelect/blob/v0.1.2/CHANGELOG.md)

---

## English

PadSelect is an unofficial patcher for the SD2SNES+ v3.1 Mk.III menu. You can choose which controller saves, loads and switches slots. For example, play on P1 and use P2 for savestates.

**Download `SD2SNES-Plus31-PadSelect-v0.1.2-win64.zip` under Assets.** Extract it on your PC and open `Plus31-PadSelect.exe`. This Windows x64 executable is unsigned and has a Japanese interface. The ZIP includes the Python CLI, source, documentation and licenses. Check its SHA-256 against `SHA256SUMS.txt`.

- **If v0.1.1 is already applied to stock v3.1, no update is needed on the console.** Diagnostics still report `0.1.1` and `P2SLOT01`.
- v0.1.2 adds optional trial patching of unfamiliar `m3nu.bin` files. The GUI offers 「試験適用…」 only after checking 34 fixed regions and other constraints. Hardware compatibility with newer firmware is unverified.
- Firmware is excluded. Obtain [stock v3.1](https://github.com/ludufre/sd2snes/releases/tag/v3.1), back up the SD card and saves, then test on a spare card. Reset and in-game menu shortcuts are outside the controller filter.

[Setup](https://github.com/wakky-rta/PadSelect/blob/v0.1.2/README.md#english) · [Testing and recovery](https://github.com/wakky-rta/PadSelect/blob/v0.1.2/TEST.md#english) · [Changelog](https://github.com/wakky-rta/PadSelect/blob/v0.1.2/CHANGELOG.md#english)
