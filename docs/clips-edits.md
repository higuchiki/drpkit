# Clips & edits

What `drpkit read --edits` reads and `drpkit compose` writes: clips, clip volume and fades, keyframes, transitions, clip colors, clip built-in FX and timeline markers. All positions are **frames at the timeline frame rate**.

| Data | `.drp` | `Project.db` |
|---|---|---|
| clips, transitions | `SeqContainer/*.xml`: `Sm2TiAudioClip`, `Sm2TiTransition` | `Sm2TiItem` via `Sm2TiTrack` |
| clip volume, fades, keyframes | the clip's `<EffectFiltersBA>` (hex) | `Sm2TiItem.EffectFiltersBA` |
| clip built-in FX | the clip's own `<FieldsBlob>` | `Sm2TiItem.FieldsBlob` |
| clip colors | `project.xml`: `Sm2TiItemLockableBlob` | `BtLockableBlob` |
| timeline markers | `project.xml`: `Sm2SequenceLockableBlob` | `BtLockableBlob` |
| timeline start | `Sm2Sequence/MediaExtents` | — |
| frame rate | `Sm2Timeline/FrameRate` (double LE) | — (frames only) |

## Clip records

| Field | Meaning |
|---|---|
| `Name` | clip name (the media file name for audio) |
| `Start` | timeline frame of the clip start (integer) |
| `Duration` | `integer|hex(double LE)` — whole frames, then the fractional part as a little-endian double, e.g. `16816|00009a999999e93f`. Plain numbers also occur |
| `In` | source frame of the clip start; empty = 0 |
| `MediaRef` | `DbId` of the media-pool item (`Sm2MpAudioClip`) |
| `MediaFilePath` | absolute path of the media file |
| `MediaTimemapBA` | `02` + big-endian double: media duration − one frame, in seconds (as written by `compose`) |
| `EffectFiltersBA` | clip volume, fades, keyframes (below) |
| `FieldsBlob` | clip built-in FX (below) |
| `VirtualAudioTrackBA` | channel mapping of the clip |
| `Flags` | bit `0x2` = clip disabled — see [Track and clip enable state](#track-and-clip-enable-state) |

The reader reports `end = start + duration`, `src_out = src_in + duration`, and the timecode of `start` (`.drp` only).

## Clip volume and fades: `EffectFiltersBA` {#clip-volume-and-fades}

A [versioned blob](file-format.md#versioned-blob) (`u32BE 2`, `u32BE length`, flag `0x80` / `0x81` zstd) whose payload is protobuf:

```text
field 1 (repeated) = effect
    1: effect type (varint)
    9 (repeated) = parameter
        1: parameter id (varint)
        3: { 1: { 2: double LE  (static value)
                  7: big-endian doubles  (curve points) } }
        10: keyframes (bytes, below)
```

Effect type **124** is “Fairlight Clip Volume and Fades”:

--8<-- "map_clip_effects.en.md"

| Param | Meaning | Unit |
|---|---|---|
| 95 | clip volume | dB |
| 97 / 98 | fade in / fade out length | frames (double) |
| 99 / 100 | fade in / fade out curve point | see [Fade curves](#fade-curves) |

Checked with `SetFades` 0/0, 48/24 and 100/7 and an FCPXML clip volume of −6 dB. Note: `Project.ExportProject` writes the last **saved** state — save after `SetFades` before exporting.

Whether `SetFades` values are stored at all is **not settled**. In that first check they were in the export and survived re-import of the `.drp`. Later, in other projects, they did not:

- in one project (24 fps media), on clips placed with `AppendToTimeline` and on existing clips after the project was reopened: `GetFades` returned the values at once, but after `SaveProject` and reopening they were 0 and the exported `EffectFiltersBA` held no fade. A clip color and `SetProperty("AudioVolume", …)` set at the same time were stored;
- six timelines built the same way in another series of projects had no fades either;
- in a project with 60 fps media, `SetFades` values remained.

The condition that decides it is not known. Read fades back after reopening the project (or from a fresh export) before trusting them. Writing the fade into the clip's `<EffectFiltersBA>` in the `.drp` (params 97 / 98, as `compose` does) and importing it was kept: `GetFades` and a second export both showed the value.

## Volume keyframes

Inside the param 95 (clip volume) message, field 10:

```text
int32BE (−16 × count)
count × ( u32LE frame | u32LE flags | double LE dB )
```

- `frame` is the **source frame number**: the clip start is the source In. Verified with a clip whose In is 144: keys at source 24 / 48 left the whole clip at the last value; keys at source 168 / 192 took effect at clip +1 s / +2 s.
- `flags` is `0x000C0000` for keys made in the UI (probably the interpolation type; not decoded). `compose` writes the same value.
- Playback, verified by rendering: linear in dB between keys, the first value before the first key, the last value after the last.
- The static value (field 3) equals the first key in UI-made data.
- UI-made keys at 24 fps: +20 s → 480, +25 s → 600, +30 s 12 f → 732; values −3 / −15 / +6 dB.

## Fade curves {#fade-curves}

Params 99 (fade in) and 100 (fade out) hold one curve point: two big-endian doubles in field 7, **(position %, level in 0.1 dB)**.

- Position is measured from the start of the fade; the level is relative to the clip volume (param 95).
- A straight fade (linear amplitude) stores **nothing** for 99 / 100.
- The rendered curve passes exactly through the point (checked at 25 / 50 / 75 / 78 %).
- With the point at 50 % the curve is the straight fade's dB curve times a constant: `(50, −20)` gives −0.8 / −2.0 / −4.0 dB at 25 / 50 / 75 %, where the straight fade gives −2.5 / −6.0 / −12.0. For other positions the shape between the ends and the point is **not modelled**.
- The reader prints e.g. `Out カーブ点 位置49%で -2.0 dB・直線 -5.8 dB より上に凸` (Out curve point: −2.0 dB at 49 %, above the straight fade's −5.8 dB, i.e. convex).
- `compose` writes straight fades only; with `--keep-clip-fx` an inherited curve point is cleared.

FCPXML `fadeIn` / `fadeOut` are ignored by Resolve on import (only the clip volume comes through).

## Transitions

`Sm2TiTransition` items on the track, between the clips:

| Field | Meaning |
|---|---|
| `PrettyType` | e.g. `Cross Fade 0DB`, `Cross Fade +3dB`, `Cross Fade -3dB` |
| `Start` | timeline frame of the transition start |
| `Duration` | length in frames |
| `AlignmentType` | below; `Position` holds the same value |

--8<-- "map_alignment.en.md"

`compose` writes `Cross Fade 0DB`, centered (`AlignmentType` 2), starting `crossfade/2` frames before the joint. The transition body (`FieldsBlob`) is the constant taken from a Resolve 21.1.1 export; it contains no clip references.

## Clip colors {#clip-colors}

One `Sm2TiItemLockableBlob` (`.drp`) / `BtLockableBlob` row (`Project.db`) per colored clip; **no record** when the clip has no color.

- `BlobOwner` = the clip's `DbId` / `Sm2TiItem_id`.
- `BlobData` = `00002711 00000003 80 28 <code>`: the lockable header, length 3, flag `0x80`, then protobuf field 5 (`0x28`) = color code.

--8<-- "map_clip_colors.en.md"

## Clip built-in FX {#clip-built-in-fx}

Voice Isolation and Dialogue Leveler set on a clip live in the clip's own `FieldsBlob`:

1. a versioned blob (`u32BE 2`, length, `0x80` / `0x81` zstd), payload protobuf;
2. after the ASCII string `FL::ClipFX`, a zlib stream (`78 9C …`);
3. inside it, plugin records in the track format: `bmd:<Name>:<ID>` + 64-byte parameter names + float32 normalized values. Parameter names may lack `::` (Dialogue Leveler `UI_…`).

Disabling the effect **removes the record**, so a record means enabled. Checked with the API `SetVoiceIsolationState` and `SetProperty`. Conversions: [Plugins](plugins.md). `compose` builds every new clip of a track from the template's earliest clip on that track and copies its `FieldsBlob` as is, so its clip built-in FX carry over to every new clip — with or without `--keep-clip-fx` (that option is about `EffectFiltersBA`: clip volume, keyframes and other effects).

## Track and clip enable state {#track-and-clip-enable-state}

| What | Where | Bit | Evidence |
|---|---|---|---|
| track enabled / disabled | `.drp`: `<Flags>` of the `Sm2TiTrack` in `SeqContainer/*.xml` | `0x2` set = disabled | one project: the two tracks switched off with `Timeline.SetTrackEnable` stored 2, every other track 0. Resolve 21.2: one track switched off with `SetTrackEnable` stored 2, the others 0, and after the exported `.drp` was imported again the API still reported that track disabled. Other bits not seen |
| clip enabled / disabled | `.drp`: `<Flags>` of the item; `Project.db`: `Sm2TiItem.Flags` | `0x2` set = disabled | two hand-edited `.drp` projects: the clips that had been replaced by a repair clip on another track at the same position stored 2 (16 and 7 clips), all other clips 0; three machine-generated projects had 0 on every clip. Resolve 21.2: one clip switched off with `TimelineItem.SetClipEnabled(False)` stored 2, the other seven clips 0, and after the exported `.drp` was imported again the API still reported that clip disabled. Mixing the Flags = 2 clips back in produced audio that is absent from Resolve's own render |

- In `Project.db`, `Sm2TiTrack.Flags` was the same on every track of a project in which a track had been disabled, so the track state is read from the `.drp` only; for a `Project.db`, `tracks` is `null`.
- The scripting API `Timeline.GetIsTrackEnabled` returns `False` for every track of a timeline that is not the current one, so the `.drp` is also a way to check timelines that are not open.

`read --edits --json` reports per timeline `tracks`: `[{name, type ("audio" / "video"), index, flags, enabled}]` (`enabled` is `true` / `false`, or `null` when the track has no `<Flags>`), and per item `flags` and `enabled`. See [CLI](cli.md#edit-output-edits-json).

## Compound clips {#compound-clips}

A clip on the timeline can point at a compound clip instead of a media file:

- `.drp`: the clip's `MediaRef` is the `DbId` of an `Sm2MpCompoundClip` in `MediaPool/**/MpFolder.xml`; the compound clip contains its own `Sm2Sequence`, whose tracks and clips are in their own `SeqContainer/*.xml`. The outer clip's `In` counts from the start of the compound clip, and the outer clip's volume and fades apply on top. Checked on one project: rebuilding the outer timeline through two compound clips (two tracks each) matched Resolve's rough-mix render with no offset (residual −71.6 dB).
- `Project.db`: the inner sequence's `Sm2Sequence.Sm2MpMedia_id` holds the compound clip's media id (`assumed`: read this way by our tools, not yet checked against a real project).

drpkit does **not** flatten compound clips: `read --edits` reports the outer clip as it is stored (position, In, duration, fades), and the clips inside the compound clip are not merged into the outer timeline. To map a position on the outer timeline to a media file and time, follow the reference as above.

## Timeline markers

One `Sm2SequenceLockableBlob` (`.drp`) / `BtLockableBlob` row (`Project.db`) per timeline that has markers; **no record** without markers.

- `BlobOwner` = the timeline's `Sm2Sequence` `DbId`.
- `FieldsBlob` = `QVariantMap {BlobData}`; `BlobData` = `00002711`, `u32BE length`, `0x80` raw / `0x81` zstd, protobuf.
- Protobuf field 2 = the marker list (other fields of the message are kept verbatim by `compose`):

```text
field 2 (repeated) = marker
    1: { 1: zigzag(frame) }           frame from the timeline start (omitted when 0)
    2: u32BE 2 | u32BE length | {
         1: {
           1: color bit (varint)
           3: note      (text)
           3: duration  (decimal string, frames)
           3: name      (text)
           6: customData (text, optional)
         } }
```

The three field-3 strings are, in order, note, duration and name. Frames count from the timeline start, as `Timeline.GetMarkers()` returns them; the reader also reports the absolute frame (`offset + start frame`, `.drp` only).

--8<-- "map_marker_colors.en.md"

Bit 256 is unused. Verified with markers made by `Timeline.AddMarker` in all 16 colors, durations 1–24, Japanese text, XML characters and customData; re-encoding the four API-made exports reproduces them **byte for byte**.

### “No markers” vs. “unreadable markers” {#markers-unreadable}

The marker blob can be zstd-compressed (flag `0x81`; seen in exports from Resolve 21.2). Reading it needs Python 3.14+ (`compression.zstd`) or the `zstandard` package. Without either, the markers cannot be decoded — and an empty list would look exactly like a timeline without markers. The JSON output keeps the two apart:

| `markers` | `markers_unreadable` | Meaning |
|---|---|---|
| `[]` | `false` | the timeline has no markers (no record) |
| list | `false` | markers read |
| `[]` | `true` | a marker record exists but could not be decoded (the reason is printed on stderr) |

Tools that check markers should stop on `markers_unreadable`, not treat it as zero markers.

## Timeline start

`Sm2Sequence/MediaExtents` holds two little-endian doubles: start seconds and span seconds. Start × fps = `Timeline.GetStartFrame()` (checked: 3600 s → 86400 and 0 → 0 at 24 fps after import). `compose` sets it to the first and last cut.
