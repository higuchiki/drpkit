# Plugins

Plugin parameters are stored as **normalized float32 values from 0 to 1** (see [plugin records](fairlight-model.md#plugin-records)). The reader converts the parameters listed here; any other parameter is printed raw with `--all`. `compose` never touches plugins: they are kept byte for byte.

Where plugins are stored:

| Where | Location | Records |
|---|---|---|
| track / bus insert slots 1–6 | `FLStudioModelBA` | `bmd:<Name>:<ID>` with kind, column, slot 0–5, record type 2 |
| track built-in FX | `FLStudioModelBA` | slot 6 Voice Isolation, 7 Dialogue Leveler, 8 Dialogue Separator, 9 Music Remixer, 10 Ducker |
| clip built-in FX | the clip's own `FieldsBlob` | see [Clips & edits](clips-edits.md#clip-built-in-fx) |

## Conversion formulas

`p` is the stored normalized value.

| Plugin | Parameter | UI value |
|---|---|---|
| De-Esser | `BMDDeesser::RANGE` (frequency) | 700 · (9000 / 700)^p Hz, shown with 3 significant digits |
| | `BMDDeesser::AMOUNT` | 100 · p % |
| | `BMDDeesser::MODE` | 0 = narrow band, 0.5 = centered bell |
| | `Deesser::REACTION` | 0.5 = medium (only value seen) |
| | `BMDDeesser::ESS_ONLY` | flag (“S only”) |
| Vocal Channel | `BMDVocalChannel::COMP_THRES` | −40 + 40p dB |
| | `BMDVocalChannel::COMP_RATIO` | 1.1 + 5.9p (`x:1`) |
| | `BMDVocalChannel::COMP_GAIN` | 20p dB |
| | `BMDVocalChannel::COMP_REACTION` | as-is (0–1) |
| | `HPF_IN` / `EQ_IN` / `COMP_IN` | flags (high-pass, EQ, compressor sections) |
| Limiter | `BMDLimiter::INPUT_GAIN` | −18 + 36p dB |
| | `BMDLimiter::THRESHOLD` (ceiling) | −24 + 24p dBTP |
| | `BMDLimiter::RELEASE` | lookup: 0.8829 = 190.55 ms (only value calibrated) |
| | `BMDLimiter::SOFT` | flag |
| Voice Isolation (track built-in slot 6, or clip) | `BMDVoiceIsolationControl::DRY_MIX` | 100 · p = amount (37 → 0.3701, 82 → 0.8201, 55 → 0.55) |
| Dialogue Leveler (clip) | `UI_BAS_PRESET` | mode = 3p: 0 allow wider dynamics, 1 optimize moderate levels, 2 more lift for low levels, 3 lift soft whispery sources |
| | `UI_ADV_RIDER_ON` / `UI_BAS_LIFTER_ON` / `UI_BAS_CLEANER_ON` | flags: reduce loud dialogue / lift soft dialogue / background reduction |
| | `UI_BAS_OUTPUT_GAIN` | 6p dB (range 0–6 dB) |

A flag is ON when `p ≥ 0.5`. A lookup value that is not in the table prints `未較正(raw=…)`.

### Generated from the map

--8<-- "map_plugins.en.md"

Linear formulas (`min + (max − min) × p`) were fixed with two or more UI points and the knob scale (range) seen in the UI (`two_point`); lookups (`calib`) hold only the values that were read on the UI.

## Track Voice Isolation on/off {#track-voice-isolation-onoff}

The track built-in Voice Isolation (slot 6) has no on/off parameter. It is bit `0x10` of the record's u32 **state flags** at offset 272 from the tag:

| Bit `0x10` | Meaning |
|---|---|
| clear | enabled |
| set | disabled — the amount stays stored |

- Verified by toggling it in the UI on two tracks: only that one byte changes (the two records are 768 bytes apart), and the amount is unchanged.
- Verified with the scripting API `Timeline.SetVoiceIsolationState`: the API then reports amount 0 for a disabled track, although the stored amount stays.
- The parameter registry (marker `0x77668866`) also changes, but it is not needed to read the state.
- Unused built-in slots also carry `0x10`. For insert plugins (`2` has been seen) and the other built-in FX the flags are **not decoded**; `--all` prints them as `state_flags`.

The reader prints it as `Voice Isolation.enabled` (`ON` / `OFF`), usable in `--expect`.

## How plugin records are stored {#how-plugin-records-are-stored}

drpkit reads these records but never writes them. This section describes what was observed when plugin records were inserted into a `.drp` with a separate tool and the file was imported into Resolve — useful if you want to do the same.

### Nested chunks

`FLStudioModelBA` (and a track preset `.dat`, below) is a tree of chunks. Each chunk is

```text
32-byte NUL-padded name | u32 kind | 0x77668866 (marker) | u32 1 | u32 length | content (length bytes)
```

The root has no name: the blob starts with the marker, `u32 1` and the length of everything after the length field. When content is added to a chunk, its own length and the root length must both be corrected. Parsed this way: 166 distinct mixer blobs from our test exports; the root length matched in 164 of them.

| Chunk | Kind | Content |
|---|---|---|
| `EffectContext` | 1 | `u32 count`, then per entry `u32 key, u32 n, n × u32 parameter id`. Keys `0x1B`–`0x24` are present by default; from `0x25` on, one entry per plugin type in use (De-Esser 7 ids `0x5BE`–`0x5C4`, Limiter 6, Vocal Channel 18). The ids were the same across timelines. Parsed exactly in all 166 blobs |
| `EffectPresets` | 2 | `u32 5`, `u32 count`, then the plugin records. **Absent on a timeline without plugins**; when inserting, it was created right after `EffectContext` |

### Records in `EffectPresets`

```text
u8 kind | u8 column | u8 0 | u8 slot | u32 body length | u32 record type | body (starts with the tag "bmd:<Name>:<ID>") | 412-byte tail
```

So a record is 12 + body length + 412 bytes; counted from the tag, the body length is at −8 and the record type at −4 (see [plugin records](fairlight-model.md#plugin-records)). All 201 records in 19 `EffectPresets` chunks of our test exports tile their chunk exactly this way.

| Record | Body length seen | Record type seen |
|---|---|---|
| De-Esser (insert) | 552, 556 | 2 |
| Vocal Channel (insert) | 1364 | 2 |
| Limiter (insert) | 484 | 2 |
| Loudness Meter (insert) | 548 | 2 |
| Voice Isolation (built-in, with parameters) | 344 | 2 |
| Dialogue Leveler (built-in, with parameters) | 488 | 1 |
| empty built-in slot (Voice Isolation, Dialogue Leveler, Dialogue Separator, Music Remixer, Ducker) | 72 | 0 |
| records whose column / slot match no strip | 344, 488 | 5 |

- `column` is the strip's column in its channel table; on a stereo track the record sits on the track's **first** column only.
- Inserting a plugin also set channel item `0x01D` (Effects In) to 1 on that strip.
- Checked once: De-Esser records added to several tracks and Vocal Channel → Limiter added to Bus 1, imported with `ImportProject` and exported again — all 42,320 compared values matched, and in a render only the voice changed (sections without voice: 0.0 dB difference). The plugin window rectangle of the copied record came along unchanged.

## Records that belong to no strip {#records-without-a-strip}

A project can hold a plugin record whose column matches no track or bus strip (seen: a Voice Isolation record with record type `5`, column 114, slot 21, in a project with a clip Dialogue Leveler). Resolve kept it in one import → export and dropped it in another. `read` does not list such a record as a strip; `read --json` reports it per timeline in `orphan_plugin_records`: `[{plugin, slot, params, kind ("track" / "bus"), column, record_type}]` (`[]` when there is none), and the text output lists it at the end of the timeline. Up to 0.1.0 it appeared as an extra strip named after its column. Not checked: a bus plugin on a renamed bus.

## Track presets (`.dat`) {#track-presets}

A Fairlight track preset (macOS: `~/Library/Preferences/Blackmagic Design/DaVinci Resolve/Fairlight/Presets/CHANNEL/*.dat`) uses the same chunks:

```text
u32BE length of the rest | 0x77668866 | u32 1 | u32 length | chunks …
```

It holds one channel table with **one column** (named after the track the preset was made from), an `EffectPresets` chunk and a `Mixes` chunk. Of three presets inspected, two held only insert-plugin records; the third also held built-in slot records (an empty Voice Isolation slot and a Dialogue Leveler with parameters).

What applying a preset in the UI did, compared with the `.dat`:

- The preset's channel-table values were copied, except per-track items: `0x002`, `0x012`, `0x0AA`, `0x0B4`, `0x0B9`, `0x0BC`, `0x13B`, `0x400`, `0x40B`, `0x458` (mute, selection, name, output, strip id and items of unknown meaning) — a UI-applied track and the `.dat` differed only in these.
- The track's insert records were replaced by the preset's.
- **The track's built-in FX records (slots 6–10) were removed as well**, so Voice Isolation and Dialogue Leveler settings on that track are gone after applying a preset. Seen on every UI-applied track in two projects (four tracks).

## Not decoded

- Plugin bypass (insert slots).
- Track-level Dialogue Leveler settings: the track record carries no `UI_…` parameters until they are set in the UI, and they cannot be set through the API.
- Parameters of other plugins (Vocal Channel EQ bands, Dialogue Separator, Music Remixer, Ducker, third-party plugins): raw with `--all`.
