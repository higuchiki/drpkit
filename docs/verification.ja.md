# 検証

[Resolve Studio 21.2 での再確認](#studio-212) と [Windows・無料版 19.1.3](#windows-free-1913) の節を除き、すべて **macOS の DaVinci Resolve Studio 21.1.1** で確かめています。Resolve Studio 21.2.0.6（macOS）では、その節に挙げた項目だけを確かめ直しました。21.1.1 の無料版を含むほかの版は未検証です。方法はいつも同じで、1か所だけ変え（画面で、スクリプトAPIで、または `drpkit write` で保存値を書いて）、書き出して比べます。音に関わるものは**書き出して測ります**。

## reader

| 対象 | 方法 |
|---|---|
| 初期値 | 新規プロジェクトのミキサーを、画面とユーザーマニュアルの初期値と照合（`tests/expect_fixture_default-01.yaml`） |
| 内蔵 Dynamics | 画面で読んだ 309 値：23 プロジェクト × 10 つまみの書き込み掃引＋個別の点（[換算](conversions.md#built-in-dynamics)）。表に使っていない 20 点での盲検 |
| writer の往復 | writer → Resolve に読み込み → 書き出し：書いた値がすべて残る（`tests/expect_fixture_roundtrip-01.yaml`）。21.2 では1つの値が戻った。[Resolve Studio 21.2 での再確認](#studio-212) 参照 |
| フェーダー | トラック −60／−200 と Bus −60／−200／+60 が書き出しで −6.0／−20.0／+6.0 dB。Bus フェーダー −20 dB はちょうど 20.0 dB 小さく書き出される。Bus のミュートで無音 |
| EQ | 種類・周波数・ゲイン・Q（6点）・レンジ・スロープを画面で1つずつ設定 |
| 処理順 | 6通りすべてを画面で選択 |
| プラグインのつまみ | 一次式のつまみごとに2点以上の画面値＋画面で見た目盛 |
| トラック Voice Isolation の有効／無効 | 2つのトラックで画面から切替、および `Timeline.SetVoiceIsolationState` |
| クリップ音量とフェード | `SetFades` の 0/0・48/24・100/7 と FCPXML のクリップ音量 −6 dB。この確認では読み込み直しても残ったが、別のプロジェクトでは保存して開き直すと消えた。[クリップと編集](clips-edits.md#clip-volume-and-fades) 参照 |
| フェードのカーブ | カーブ点 25／50／75／78 % で書き出して測定、ほかに画面で作った7例 |
| 音量キーフレーム | 画面で +20 秒／+25 秒／+30 秒12フレームに付けたキー、フレームの起点を決めるための In＝144 のクリップ、合成音の書き出しで補間を測定 |
| クリップ内蔵FX | `SetVoiceIsolationState` と `SetProperty` で設定・解除 |
| マーカー | `Timeline.AddMarker` で作った16色・長さ1〜24・日本語・XML 記号・customData。4本の書き出しを符号化し直すとバイト単位で一致 |
| タイムラインの開始 | 読み込み後に 24 fps で 3600 秒 → `GetStartFrame()` 86400、0 → 0 |

## compose

| 対象 | 方法 |
|---|---|
| 素材の形式 | 28通りの素材形式（WAV 16/24/32f、FLAC 16/24、AAC、MP3 × 44.1/48 kHz × モノラル/ステレオ）を網羅する 56 本の合成プロジェクトを読み込み、全クリップが指定の位置・In 点・フェードで *オンライン* になり、両チャンネルで音が出る |
| ミキサーの保持 | プラグインと Dynamics を持つ4話者のテンプレートに、カット・クロスフェード・フェードアウト・キーフレームを入れて合成。ミキサーが保たれ、区間ごとのラウドネスが原本と一致（0.0 LU） |
| 1トラックに複数素材 | モノラルのトラックにモノラル FLAC とステレオ WAV を並べ、それぞれ1つのメディアプール項目として *オンライン* で読み込み |
| マーカー | マーカーのないテンプレートへの書き込み、既存マーカーの置き換え、最初のカットがテンプレートの先頭にないタイムラインでの絶対フレーム指定。すべて `Timeline.GetMarkers()` で同じ値が読めた |


## Resolve Studio 21.2 での再確認 {#studio-212}

macOS、DaVinci Resolve Studio 21.2.0.6、2026年12月。スクリプトAPIで検証用プロジェクトを 21.2 に読み込んで書き出し直し、前後の `read --json`／`read --edits --json` を比べました。表にあるものは API の値とも照合しています。確かめ直したのは下の項目だけで、このページのほかの結果は 21.1.1 のものです。

| 項目 | 21.2.0.6 での結果 |
|---|---|
| 初期値 | 新規プロジェクトが `tests/expect_fixture_default-01.yaml` と 38 項目中 38 項目一致 |
| フェード・フェードのカーブ・音量キーフレーム | 読み込み → 書き出しで保たれた。フェードの fixture で `TimelineItem.GetFades()` が 48／24 を返した |
| マーカー | 4つのマーカーの fixture（長さ・日本語・XML 記号・customData）と16色の fixture が保たれ、`Timeline.GetMarkers()` が reader と一致 |
| Bus フェーダー・トラック Voice Isolation 無効・クリップ Voice Isolation | 読み込み → 書き出しで保たれた（reader の出力が同一） |
| `compose` | 合成音から作った3本（2トラック・4トラック・24 フレームのクロスフェード）：全クリップが *オンライン*、位置・ソース In・フェード・色・クロスフェード・タイムラインの開始 86400 が指定どおり。`compose` で書いたマーカーも `Timeline.GetMarkers()` で同じ値が読めた |
| 素材の形式 | 代表の4組だけ（WAV 24bit 48 kHz ステレオ、MP3 44.1 kHz モノラル、AAC（`.m4a`）48 kHz ステレオ、FLAC 24bit 44.1 kHz モノラル。それぞれ 16bit の WAV か FLAC のクリップの後ろに合成）：全クリップが指定の位置・ソース In・フェードで *オンライン*。28通りを網羅する 56 本はやり直していない |
| トラックとクリップの有効／無効 | `SetTrackEnable`／`SetClipEnabled` で切ったトラックとクリップにだけ `<Flags>` のビット `0x2` が立ち、書き出した `.drp` を読み込み直しても API はどちらも無効と返した（[クリップと編集](clips-edits.md#track-and-clip-enable-state)） |
| 実音 | 書き出して測定：`drpkit write` でフェーダーの保存値を −60 にした Track 1 は原本より −6.0 dB（RMS −24.076 → −30.076 dBFS）。4トラックのプロジェクトでは先頭と末尾の 0.25 秒（フェード）が −22.82 dB で中央の −18.05 dB より低く、クリップの間は無音 |
| writer の往復 — **違いあり** | 書いた18値のうち17値が保たれた。Track 2 の EQ 帯域1の周波数（`eq_band1_freq`、項目 `0x0F1`）は 160 Hz と書いたものが 70 Hz に戻った。21.1.1 では 160 Hz のまま。原因は未解明。[未解読](unresolved.md) 参照 |
| 保存時の 0 値 — **違いあり** | 21.2 は保存のとき、値が 0 のクリップ音量とフェードの記録を省く（`EffectFiltersBA` に種別124の空の入れ物だけが残る。0 でない値は残る）。reader は記録のない値を出さないので、`--edits` の出力を比べるときは `volume_db`／`fade_in`／`fade_out` がないものを 0 とみなす。21.1.1 でも同じかは確かめていない |
| クリップ Dialogue Leveler | 読み込み → 書き出しで記録が保たれた（原本と書き出し直しでストリップもプラグイン記録も同じ）。0.2.0 の reader で比較。それ以前の比較は、どのストリップにも当たらないプラグイン記録で止まっていた（reader が余分なストリップとして出していた記録で、Resolve を通すと2回のうち1回は消えた。[プラグイン](plugins.md#records-without-a-strip)）。クリップの設定そのものは未解読のまま |

21.2 で確かめ直していないもの（上の 21.1.1 の結果のまま）：内蔵 Dynamics の 309 点、EQ を1つずつ変えた確認、処理順、プラグインのつまみ、フェードのカーブの書き出し測定点、書き出しによる音量キーフレームの補間測定、素材形式の 56 本すべて、4話者テンプレートのラウドネス。[Windows・無料版 19.1.3](#windows-free-1913) の節は変わりません。

## Windows・無料版 19.1.3 {#windows-free-1913}

Windows 11、DaVinci Resolve 19.1.3（build 7・無料版）、Python 3.10.6。この版での結果であり、無料版全般や 21.1.1 についての記述ではありません。

| 項目 | 結果 |
|---|---|
| 読み取り・`write`・`compose` | 書き出しを読み取り、書き換え・合成したプロジェクトを読み込めた。この環境向けの修正：コマンド出力を UTF-8 に統一（CP932 で `UnicodeEncodeError` が出ていた）、Resolve 19 のマーカー形式、名前が空のトラックを `@A1`／`@A2` で指定、Bus フェーダーの位置 |
| EQ 周波数（`--eq-freq`） | 整数Hz の18指定を読み込み→書き出し直し、17が完全一致。Bus band5 の 1399 Hz は 1392 Hz になった。画面で 1399 Hz を入力・保存・再読み込みしても同じ。規則は未解明なので、書き出し直したファイルを `--verify-eq` で確認する |
| フェーダー | −6 dB の実音は −6.000001 dB |
| EQ のゲインと種類 | 440 Hz・Q2・＋6 dB は *Fire* で ＋8.108108 dB、*Earth* で ＋6.000000 dB。種類だけを変えた対照で、書き込みの誤りではなく種類による特性。ゲインを比べるときは種類をそろえる |
| コンプの Mix | −30 dB・3:1・メイクアップ0 で、Mix0 は圧縮音のみ。Mix50・75・100 は `Mix0の音 ＋ (Mix/100)² × 無処理音` と離れた2区間で 24bit の1段階以内で一致。Mix100 の実測は ＋3.028825 dB。Mix は Wet の割合ではないが、`.drp` には画面の値のまま保存されるので、反転・二乗せず画面の値を書く |

実音の測定は 440 Hz の定常音で、元のルーティングでは右チャンネルが無音でした。音声一般・全設定・左右の振る舞い・聴感までは確かめていません。Dialogue Leveler などの未解読項目は[未解読](unresolved.md)のとおりで、`Project.db` への直接書き込みには対応していません。

## 自動テスト {#automated-tests}

```bash
python3 -m unittest discover -s tests -t . -v
```

GitHub Actions が Ubuntu・macOS・Windows、Python 3.9 と 3.12 で実行し（手元の Resolve 19 書き出しが必要なテストはそこでは省略）、コミットされた全 `.drp` のプライバシー検査も行います。compose のテストには `ffmpeg`／`ffprobe` が必要です。

| テスト | 確かめること |
|---|---|
| `test_dyn_law` | Dynamics の換算を、Resolve の画面で読んだ値と照合 |
| `test_fixtures` | reader の初期値と往復、フェード、Bus フェーダー、writer（指定したセルだけが変わる・上書きを拒否・エラー時に出力も一時ファイルも残さない・複数タイムラインでの `--timeline`） |
| `test_drp_compose` | 合成：reader での往復、ミキサーと zip のバイト単位の保持、28形式の素材情報を Resolve 自身の書き出しと照合、不正なカット表を出力なしで拒否、書いたファイルを読み直してカット表と照合（Duration／In／素材パス／クロスフェードを改ざんすると拒否）、書き込み失敗時にファイルを残さない、クロスフェードの余白、キーフレーム、クリップFX の引き継ぎ |
| `test_markers_media_cli` | トラック Voice Isolation の有効／無効、マーカー（読み取り・バイト単位の再符号化・compose での追加／置換／保持／消去・不正入力）、1トラックに複数の素材、`drpkit` コマンド、プライバシー検査そのもの |

ドキュメントのビルドでは、生成した表が `drpkit/fairlight_map.yaml` と一致することも確かめます（`python tools/gen_map_docs.py --check`）。

## テスト用 fixture

fixture は合成したものです：生成した正弦波を置いた新規の Resolve プロジェクト。**実案件や収録音声は含みません**。fixture は `.drp` の書き出しだけなので、Resolve に読み込むと素材はオフライン表示になります（テストには不要）。

`.drp` はコミット前に `tools/sanitize_drp.py` を通し、機器 ID、Resolve のユーザー UUID（公開用の固定値に置換）、プロジェクト設定に保存される絶対パスを消します。`tools/sanitize_drp.py --check` が何も報告しないことが条件です。検査はホーム／ボリュームのパス（macOS・Linux・Windows）、メールアドレス、機器 ID とユーザー UUID を、16進のブロブや zlib／zstd のストリームの中まで再帰的に展開して探します。

最初の fixture を Resolve で再リンクするには、プロジェクトが期待するパスに2つのファイル（10 秒・48 kHz・モノラル・16 ビット）を作ります。

```bash
mkdir -p /tmp/rfr-fixture
ffmpeg -f lavfi -i "sine=frequency=1000:sample_rate=48000:duration=10" -ac 1 -c:a pcm_s16le /tmp/rfr-fixture/sine1k.wav
ffmpeg -f lavfi -i "anullsrc=r=48000:cl=mono" -t 10 -c:a pcm_s16le /tmp/rfr-fixture/silence.wav
```

## スクリプトAPIで検証用プロジェクトを作るとき {#scripting-api-notes}

drpkit はスクリプトAPIを呼びません。API は検証用プロジェクトを作り、結果を確かめるためだけに使いました。そのときに手間取ったことです。

- `ProjectManager.ExportProject(名前, パス, False)`（`withStillsAndLUTs=False`）は `None` を返し、ファイルができなかった。既定（`True`）なら書き出せた。`ExportProject` は開いていないプロジェクトにも使える。
- プロジェクトのフォルダをディスク上でライブラリの外へ退避したら、同じ名前で `ImportProject` する前に `ProjectManager.GotoRootFolder()` で一覧を読み直す。読み直さないと `ImportProject` は `False` を返し（別の回ではスクリプトがタイムアウト）、何も作られなかった。
- `LoadProject` で別のプロジェクトを開くと、**閉じた側のプロジェクトの `Project.db` が書き直される**（中身を変えていなくても更新時刻と MD5 が変わった）。変えていないことを示すには、ファイルのハッシュではなく中身（クリップの位置・フェード）を照合する。人が開いているプロジェクトがあるときは別のプロジェクトを開かない。
- Resolve 21.2 を外部スクリプトから背景で起動したとき、`Quit()` は `True` を返したのに、ある回では 600 秒たってもプロセスが終わらなかった（別の回では 6 秒で終わった）。Resolve を起動し直す前に、プロセスが消えたことを確かめる。
- Resolve 21.2：`Timeline.GetItemListInTrack("audio", n)` はクロスフェード（トランジション）もアイテムとして返し、その `GetSourceStartFrame()` は `None` を返す。数えたり比べたりする前にクリップと分ける。
- Resolve 21.2：`MarkIn`／`MarkOut` で範囲を決めた（`SelectAllFrames` が `False`）音声だけの WAV のジョブでは、Deliver ページを開いていても `Project.StartRendering([job])` が `False` を返した。同じジョブを `SelectAllFrames` を `True`（タイムライン全体）にすると始まり、完了した（音声コーデックは `lpcm`）。

## 根拠の限界

- 較正表（※）を、それを作ったのと同じ Resolve の版で照合しても循環します。独立した根拠は盲検と書き出しの測定です。
- ミキサーがバイト単位で同じでも、あらゆる場合に音が同じとは限りません。ラウドネスの比較は1つのテンプレートについてのものです。
- どれも Resolve の更新で変わる可能性があります。
