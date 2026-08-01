# M60-5 Four-River Region Calibration

## Status

Phase B complete: two real 2586x1530 replay frames now calibrate and
orientation-normalize rows 0-1 of all four rivers plus the two meld zones that
were visibly confirmed in the Phase A frame.

Tile-by-tile river recognition, river row 2, riichi markers, and complete
four-seat meld coverage remain pending.

## Phase B evidence

The accepted Phase B capture is:

```text
packages/py-core/artifacts/screen-capture/
  m60-5-late-rivers-riichi-melds-20260801-03.png
```

It is an untouched East 1, turn 10 frame with these properties:

* dimensions: 2586x1530;
* source SHA-256:
  `0fff148cc737b7d8fcb0da1ffdad0ff5722de1b6c69afcc3e9c16a19c453b33d`;
* all four first rows contain six unobstructed discards;
* second rows contain 2/3/2/2 visible discards for bottom/right/top/left;
* no automatic clicks or game mutations were performed.

The expanded layout SHA-256 is
`227b47aa37268d2fc2009c2cc46fb6249652a80aed0c6c9d04539d47734fad14`.
The accepted ignored report is:

```text
packages/py-core/artifacts/screen-table-evidence/
  m60-5-late-rivers-riichi-melds-20260801-03-v1/evidence.report.json
```

Visual inspection confirmed all eight normalized crops. The rotations remain
0/270/180/90 degrees for bottom/right/top/left; manzu text is upright and
white dragons remain intact after normalization. This frame has no confirmed
horizontal riichi discard and does not confirm top/left meld zones.

## Phase A evidence

The user opened a Riichi City replay at East 1, turn 9 with visible discards
for all four seats and open melds. The untouched local capture is:

```text
packages/py-core/artifacts/screen-capture/
  m60-5-four-rivers-melds-20260801-01.png
```

Properties:

* client title: `麻雀一番街`;
* dimensions: 2586x1530;
* source SHA-256:
  `9f0fdef0682d63978d636824c76d7479df7af4b8b429d87a5ce2ef8b512e83ba`;
* four first-row rivers are unobstructed;
* bottom and right meld zones are visibly populated and confirmed;
* no automatic clicks or game mutations were performed.

The committed provisional layout is
`packages/py-core/examples/screen_table_layout.riichi-city-2586x1530.v0.json`.
Its accepted SHA-256 for this evidence run is
`c8682a9ee871548a24ba150093ffc88d71d8ad1f3efe6d2e5a9375a1707e99de`.

The accepted ignored report is:

```text
packages/py-core/artifacts/screen-table-evidence/
  m60-5-four-rivers-melds-20260801-01-row0-v3/evidence.report.json
```

## Orientation result

The layout normalizes every river toward an upright local view:

| Screen position | Seat | River row | Rotation |
|---|---:|---:|---:|
| bottom | 0 | 0-1 | 0 degrees |
| right | 1 | 0-1 | 270 degrees |
| top | 2 | 0-1 | 180 degrees |
| left | 3 | 0-1 | 90 degrees |

The first exploratory pass incorrectly used the opposite rotations for the
left and right sides. Visual inspection of manzu text exposed the error:
`萬` appeared above the numeral. The accepted v3 evidence corrects both
directions. It also removes two candidate meld crops that actually contained
wall tiles rather than melds. Those exploratory ignored artifacts remain
local but are not part of the committed layout.

## Delivered code

`screen_table_layout_v1` validates:

* exact source image dimensions;
* unique, safe region names;
* seat, kind, bounds, row, and rotation values;
* river rows restricted to 0-2;
* meld regions prohibited from declaring river rows.

`screen_table_layout_cli`:

* crops regions from an immutable source screenshot;
* applies lossless 0/90/180/270-degree normalization;
* protects existing evidence unless overwrite is explicit;
* records source/config/crop SHA-256 values and normalized dimensions;
* writes `screen_table_region_evidence_v1`.

Example:

```text
python -m mahjong_agent.sources.screen_table_layout_cli \
  --config examples/screen_table_layout.riichi-city-2586x1530.v0.json \
  --image artifacts/screen-capture/m60-5-late-rivers-riichi-melds-20260801-03.png \
  --output-dir artifacts/screen-table-evidence/m60-5-rows0-1
```

## Safety boundary

This phase extracts evidence only. It does not:

* label individual discard slots;
* claim tile recognition confidence;
* infer discard chronology from a single frame;
* fabricate mjai events;
* mark `public_events` coverage complete;
* unlock screen-side defense advice.

## Verification

* focused table-layout extraction: 5 passed;
* full Python suite: 637 passed, 3 skipped;
* Rust formatting: passed;
* Rust core: 12 passed;
* Web production build: passed, 32 modules.

## Next capture gates

1. Capture a later-turn replay frame that visibly contains river row 2.
2. Capture a horizontal riichi discard.
3. Capture populated top and left meld zones, because their candidate regions
   were not confirmed in the first frame.
4. Add explicit per-slot regions and independently transcribed tile truth.
5. Only after labeled static accuracy passes, add stable frame-to-frame append
   tracking and conservative correction handling.
