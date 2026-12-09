# 更新履歴

英語版の正本は [CHANGELOG.md](https://github.com/higuchiki/drpkit/blob/main/CHANGELOG.md) です。

## 0.2.0 — 2026-12-09

### 追加
- `read --edits --json`：タイムラインごとの `tracks`＝`[{name, type（"audio"/"video"）, index, flags, enabled}]`。
  `Sm2TiTrack` の `<Flags>` のビット `0x2` が立っていれば無効（`.drp` のみ。`Project.db` では `null`）。
- `read --edits --json`：項目ごとの `flags` と `enabled`（項目の `Flags` のビット `0x2`＝クリップ無効）。
- `read --edits --json`：`markers_unreadable`。マーカーの記録はあるが復号できないとき `true`（例：`compression.zstd`／`zstandard` のない環境で zstd 圧縮の記録）。このとき `markers` は `[]`。`false` で `[]` ならマーカーなし。
- `write --eq-freq 名前:バンド=Hz`：EQ の周波数を整数Hzで指定。連動するノブ位置・帯域も同時に書く。小数・範囲外・raw `--set` との競合は拒否。
- `write --verify-eq`：Resolve から書き出し直したファイルを `--eq-freq` の指定と照合する読み取り専用の確認（一致0／不一致1／指定エラー2）。Resolve は読み込み時に値を変えることがある（無料版 19.1.3 で 1399 Hz → 1392 Hz）。
- 名前が空のトラックを strip id で指定する `@A1`／`@A2`（ステレオの継続列も含む）。
- `read`：Resolve 19 のタイムラインマーカー形式（21 形式と両対応）。名前が空の編集トラックを `@A1` などで表示。
- GitHub Actions：テストに Windows を追加（Ubuntu・macOS・Windows × Python 3.9・3.12）。
- Windows 11 の無料版 DaVinci Resolve 19.1.3（build 7）・Python 3.10.6 で確認（「検証」参照）。21.1.1 を含むほかの無料版は未検証。
- macOS の DaVinci Resolve Studio 21.2.0.6 で一部を確かめ直した：初期値・フェード・フェードのカーブ・キーフレーム・マーカー・compose（3本と素材形式4組）・トラック／クリップの有効フラグ（スクリプトAPIで確認済みになった）・書き出した実音（「検証」参照）。21.2 での既知の違い：`--set` で 160 Hz と書いた帯域1の EQ 周波数が 70 Hz に戻る（原因は未解明）。値が 0 のクリップ音量・フェードの記録は保存時に省かれる（ないものは 0 とみなす）。

### 修正
- Windows：コマンド出力を UTF-8 に統一（CP932 で `UnicodeEncodeError` が出ていた）。テストも UTF-8 で読む。
- `write` の Bus フェーダーの位置探索。書き込み後の検証を表番号で区別し、名前が空の表どうしが衝突しないようにした。
- EQ band2〜5 の Hz だけの書き込みを拒否（Resolve は Hz だけでは反映しない）。ノブ位置・帯域も必要。
- `read`：名前の無いトラックの内蔵FXを `@A1`・`@A2`… に出す（列の名前が付いた別のストリップとして出ていた）。
- `read`：どのトラック・Bus のストリップにも当たらないプラグイン記録をストリップとして出さない。`read --json` の `orphan_plugin_records` と、テキスト出力の末尾に出す。
- `Project.db` の `read --edits`：読めないマーカー記録が1件あっても、残りのマーカーを読む。
- Windows で `read_edits` をライブラリとして使うとき、読めないマーカーの通知が、標準エラー出力が UTF-8 でなくても `UnicodeEncodeError` にならない。

### 変更（ドキュメント）
- `SetFades`：値は常に保存されるわけではない。最初の確認では読み込み直しても残ったが、別のプロジェクトでは保存して開き直すと消えた。条件は未解明。
- プラグイン記録：タグの 8 バイト前の u32 は本体長、4 バイト前の u32 は未解読の記録の型（挿入プラグインは `2`）。以前は「所属」と書いていた。
- Bus のソロは対象外（Resolve の Bus にはソロボタンがない）。Bus のパンは未照合のまま。

### 追加（ドキュメント）
- プラグイン記録の保存のされ方（`EffectPresets`／`EffectContext` チャンク）とトラックプリセット（`.dat`）。画面でプリセットを当てるとトラックの内蔵FX記録も消えること。
- トラックとクリップの有効／無効、コンパウンドクリップ、「マーカーがない」と「マーカーが読めない」の区別。
- 素材：形式ごとの再生のずれの観測（MP3 は 2257 標本遅れ、ほかは 0）、`.aifc` の読み込み、ブロードキャスト WAV のフレームレート。
- 検証：スクリプトAPIで検証用プロジェクトを作るときの注意。
- ドキュメントサイト（MkDocs Material、英語と日本語）を https://higuchiki.github.io/drpkit/ に公開：コマンドリファレンス、カット表、`.drp`／`Project.db` の構造、全項目つきの Fairlight ミキサー、換算、プラグイン、クリップと編集、素材、未解読、検証。項目の表は `drpkit/fairlight_map.yaml` から生成（`tools/gen_map_docs.py`）。GitHub Actions で公開。

## 0.1.0 — 2026-10-18

最初のパッケージ版。DaVinci Resolve Studio 21.1.1（macOS）で確認。

### 追加
- Python パッケージ `drpkit`（Python 3.9 以上、PyYAML、任意で `zstandard`）とコマンド `drpkit read | write | compose`。
  `fairlight_reader.py`・`fairlight_writer.py`・`drp_compose.py` は互換用の薄い入口として残す。
- `read`：トラック内蔵 Voice Isolation の有効／無効（`Voice Isolation.enabled`）。プラグイン記録の状態フラグ（ビット `0x10`）から。
  `--all` でほかのプラグインの状態フラグも生値で出す。
- `read --edits`：タイムラインマーカー（フレーム、タイムライン開始からの位置、16色、名前、メモ、長さ、customData）とタイムラインの開始フレーム。
- `compose`：カット表の `media` 列。1トラックに複数の音声ファイル（BGM など）を置け、それぞれが独立したメディアプール項目になる。
- `compose`：カット表の `markers`。タイムラインマーカーの書き込み・置き換え・消去（絶対 `frame` または `offset`）。
- `tools/sanitize_drp.py`：`.drp` の fixture をコミットする前に、機器 ID と保存された絶対パスを消す。`--check` で残りを報告。
- GitHub Actions：Ubuntu と macOS、Python 3.9 と 3.12 での単体テストと、プライバシー検査。

### 変更
- 項目の対応表を `configs/fairlight_map.yaml` から `drpkit/fairlight_map.yaml`（パッケージのデータ）へ移動。
- コミット済みの全 `.drp` fixture を再度消毒：機器 ID とプロジェクト設定内の絶対パスを置換。テストが使う内容は不変。

### まだ解読していないもの
トラック単位の Dialogue Leveler の設定、トラックのオートメーションレーン、キーフレームのフラグ、項目 `0x0B9`、プラグインのバイパス、Bus のソロ。
