# プラグイン

プラグインのパラメーターは **0〜1 に正規化された float32** で保存されています（[プラグイン記録](fairlight-model.md#plugin-records) 参照）。reader はここに挙げたパラメーターを換算し、それ以外は `--all` で生値を出します。`compose` はプラグインに触れず、バイト単位でそのまま残します。

プラグインの置き場所：

| 場所 | 位置 | 記録 |
|---|---|---|
| トラック／Bus の挿入スロット1〜6 | `FLStudioModelBA` | 種別・列・スロット 0〜5・記録の型 2 の `bmd:<名前>:<ID>` |
| トラック内蔵FX | `FLStudioModelBA` | スロット 6 Voice Isolation、7 Dialogue Leveler、8 Dialogue Separator、9 Music Remixer、10 Ducker |
| クリップ内蔵FX | クリップ自身の `FieldsBlob` | [クリップと編集](clips-edits.md#clip-built-in-fx) 参照 |

## 換算式

`p` は保存されている正規化値です。

| プラグイン | パラメーター | 画面値 |
|---|---|---|
| De-Esser | `BMDDeesser::RANGE`（周波数） | 700 · (9000 / 700)^p Hz、有効数字3桁で表示 |
| | `BMDDeesser::AMOUNT` | 100 · p % |
| | `BMDDeesser::MODE` | 0＝ナローバンド、0.5＝センターベル |
| | `Deesser::REACTION` | 0.5＝medium（観測した値のみ） |
| | `BMDDeesser::ESS_ONLY` | フラグ（「S のみ」） |
| Vocal Channel | `BMDVocalChannel::COMP_THRES` | −40 + 40p dB |
| | `BMDVocalChannel::COMP_RATIO` | 1.1 + 5.9p（`x:1`） |
| | `BMDVocalChannel::COMP_GAIN` | 20p dB |
| | `BMDVocalChannel::COMP_REACTION` | そのまま（0〜1） |
| | `HPF_IN`／`EQ_IN`／`COMP_IN` | フラグ（ハイパス・EQ・コンプレッサーの各部） |
| Limiter | `BMDLimiter::INPUT_GAIN` | −18 + 36p dB |
| | `BMDLimiter::THRESHOLD`（上限） | −24 + 24p dBTP |
| | `BMDLimiter::RELEASE` | 対応表：0.8829＝190.55 ms（較正した値はこれのみ） |
| | `BMDLimiter::SOFT` | フラグ |
| Voice Isolation（トラック内蔵スロット6、またはクリップ） | `BMDVoiceIsolationControl::DRY_MIX` | 100 · p＝量（37 → 0.3701、82 → 0.8201、55 → 0.55） |
| Dialogue Leveler（クリップ） | `UI_BAS_PRESET` | モード＝3p：0 ダイナミクスを広く、1 中程度のレベルに最適化、2 低いレベルをより持ち上げる、3 ささやき声を持ち上げる |
| | `UI_ADV_RIDER_ON`／`UI_BAS_LIFTER_ON`／`UI_BAS_CLEANER_ON` | フラグ：大きな声を抑える／小さな声を持ち上げる／背景ノイズ低減 |
| | `UI_BAS_OUTPUT_GAIN` | 6p dB（範囲 0〜6 dB） |

フラグは `p ≥ 0.5` で ON。対応表にない値は `未較正(raw=…)` と出します。

### 対応表から生成

--8<-- "map_plugins.ja.md"

一次式（`min + (max − min) × p`）は2点以上の画面値と、画面で見たつまみの目盛（範囲）で確定したもの（`two_point`）、対応表（`calib`）は画面で読んだ値だけを持っています。

## トラック Voice Isolation の有効／無効 {#track-voice-isolation-onoff}

トラック内蔵の Voice Isolation（スロット6）には有効／無効のパラメーターがありません。タグから 272 バイト目の u32 **状態フラグ**のビット `0x10` が有効／無効を表します。

| ビット `0x10` | 意味 |
|---|---|
| 立っていない | 有効 |
| 立っている | 無効（量は保存されたまま） |

- 2つのトラックで画面から切り替えて確認：変わるのはその1バイトだけ（2つの記録は 768 バイト離れている）で、量は変わらない。
- スクリプトAPI `Timeline.SetVoiceIsolationState` でも確認：無効にしたトラックについて API は量 0 を返すが、保存された量は残る。
- パラメーターの登録表（目印 `0x77668866`）も変わるが、状態を読むのには不要。
- 使っていない内蔵スロットも `0x10`。挿入プラグイン（`2` を観測）とほかの内蔵FX のフラグは**未解読**で、`--all` で `state_flags` として出します。

reader は `Voice Isolation.enabled`（`ON`／`OFF`）として出し、`--expect` でも使えます。

## プラグイン記録の保存のされ方 {#how-plugin-records-are-stored}

drpkit はこの記録を読みますが、書きません。ここでは、別の道具で `.drp` にプラグイン記録を差し込み、Resolve に読み込んだときに観測したことを書きます。同じことをしたい人向けです。

### 入れ子のチャンク

`FLStudioModelBA`（と下のトラックプリセット `.dat`）はチャンクの木です。1つのチャンクは

```text
名前 32 バイト（NUL 埋め） | u32 種別 | 0x77668866（目印） | u32 1 | u32 長さ | 中身（長さバイト）
```

ルートには名前がなく、ブロブの先頭が目印・`u32 1`・長さ欄より後ろ全体の長さです。チャンクに中身を足したら、そのチャンク自身の長さとルートの長さの両方を直します。この読み方で確認：自前の検証用書き出しにある 166 種類のミキサーブロブ。ルートの長さは 166 のうち 164 で一致。

| チャンク | 種別 | 中身 |
|---|---|---|
| `EffectContext` | 1 | `u32 件数`、続いて1件ごとに `u32 キー, u32 n, n × u32 パラメーター ID`。キー `0x1B`〜`0x24` は既定であり、`0x25` 以降は使っているプラグインの種類ごとに1件（De-Esser は ID 7個 `0x5BE`〜`0x5C4`、Limiter 6個、Vocal Channel 18個）。ID はタイムラインをまたいで同じ値だった。166 のブロブすべてで過不足なく読めた |
| `EffectPresets` | 2 | `u32 5`、`u32 件数`、続いてプラグイン記録。**プラグインのないタイムラインにはない**。差し込むときは `EffectContext` の直後に新しく作った |

### `EffectPresets` の記録

```text
u8 種別 | u8 列 | u8 0 | u8 スロット | u32 本体長 | u32 記録の型 | 本体（タグ "bmd:<名前>:<ID>" から始まる） | 末尾 412 バイト
```

記録は 12＋本体長＋412 バイトです。タグから数えると、本体長は −8、記録の型は −4 にあります（[プラグイン記録](fairlight-model.md#plugin-records) 参照）。自前の検証用書き出しにある 19 個の `EffectPresets` の 201 記録すべてが、この長さで過不足なく並んでいました。

| 記録 | 観測した本体長 | 観測した記録の型 |
|---|---|---|
| De-Esser（挿入） | 552、556 | 2 |
| Vocal Channel（挿入） | 1364 | 2 |
| Limiter（挿入） | 484 | 2 |
| Loudness Meter（挿入） | 548 | 2 |
| Voice Isolation（内蔵・パラメーターあり） | 344 | 2 |
| Dialogue Leveler（内蔵・パラメーターあり） | 488 | 1 |
| 空の内蔵スロット（Voice Isolation・Dialogue Leveler・Dialogue Separator・Music Remixer・Ducker） | 72 | 0 |
| 列・スロットがどのストリップにも当たらない記録 | 344、488 | 5 |

- `列` はそのストリップのチャンネル表での列。ステレオのトラックでは、記録はトラックの**先頭の列**にだけ置く。
- プラグインを差し込むと、そのストリップのチャンネル項目 `0x01D`（エフェクトIn）も 1 にした。
- 1回確認：複数トラックへの De-Esser の記録と、Bus 1 への Vocal Channel → Limiter を足し、`ImportProject` で読み込んで書き出し直すと、照合した 42,320 個の値がすべて一致し、書き出した音では声だけが変わった（声のない区間の差は 0.0 dB）。写した記録のプラグイン画面の位置・大きさもそのまま入った。

## どのストリップにも当たらない記録 {#records-without-a-strip}

列がどのトラック・Bus のストリップにも当たらないプラグイン記録が入っていることがあります（観測：クリップ Dialogue Leveler のあるプロジェクトで、記録の型 `5`・列 114・スロット 21 の Voice Isolation の記録）。Resolve で読み込み → 書き出しをすると、残った回と消えた回がありました。`read` はこの記録をストリップとしては出しません。`read --json` ではタイムラインごとの `orphan_plugin_records` に出ます：`[{plugin, slot, params, kind（"track"／"bus"）, column, record_type}]`（無ければ `[]`）。テキスト出力ではタイムラインの末尾に出ます。0.1.0 までは、列の名前が付いた余分なストリップとして出ていました。未確認：名前を変えた Bus に挿したプラグイン。

## トラックプリセット（`.dat`） {#track-presets}

Fairlight のトラックプリセット（macOS：`~/Library/Preferences/Blackmagic Design/DaVinci Resolve/Fairlight/Presets/CHANNEL/*.dat`）も同じチャンクでできています。

```text
u32BE 以降の長さ | 0x77668866 | u32 1 | u32 長さ | チャンク …
```

チャンネル表1つ（**1列**。列名はプリセットを作ったトラックの名前）、`EffectPresets`、`Mixes` を持ちます。調べた3つのプリセットのうち2つは挿入プラグインの記録だけ、残る1つは内蔵スロットの記録（空の Voice Isolation 枠と、パラメーターのある Dialogue Leveler）も持っていました。

画面でプリセットを当てた結果を `.dat` と比べると：

- プリセットのチャンネル表の値が写る。ただしトラック固有の項目 `0x002`・`0x012`・`0x0AA`・`0x0B4`・`0x0B9`・`0x0BC`・`0x13B`・`0x400`・`0x40B`・`0x458`（ミュート・選択・名前・出力先・ストリップ番号・意味不明の項目）は写らない。画面で当てたトラックと `.dat` の差はこれらだけだった。
- トラックの挿入プラグインの記録は、プリセットの記録に置き換わる。
- **トラックの内蔵FX記録（スロット6〜10）も消える**。プリセットを当てると、そのトラックの Voice Isolation・Dialogue Leveler の設定はなくなります。2つのプロジェクトで、画面で当てたトラックすべて（4本）で観測。

## 未解読

- プラグインのバイパス（挿入スロット）。
- トラック単位の Dialogue Leveler の設定：画面で設定するまでトラックの記録に `UI_…` のパラメーターがなく、API からも設定できない。
- ほかのプラグインのパラメーター（Vocal Channel の EQ バンド、Dialogue Separator、Music Remixer、Ducker、他社製プラグイン）：`--all` で生値。
