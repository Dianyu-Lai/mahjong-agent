# M60-5 Four-River Region Calibration

## Status

Phase A complete: one real 2586x1530 replay frame now calibrates and
orientation-normalizes row 0 of all four rivers plus the two meld zones that
are visibly confirmed in that frame.

Tile-by-tile river recognition, later river rows, riichi markers, and complete
four-seat meld coverage remain pending.

## Real evidence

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
| bottom | 0 | 0 | 0 degrees |
| right | 1 | 0 | 270 degrees |
| top | 2 | 0 | 180 degrees |
| left | 3 | 0 | 90 degrees |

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
  --image artifacts/screen-capture/m60-5-four-rivers-melds-20260801-01.png \
  --output-dir artifacts/screen-table-evidence/m60-5-row0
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

1. Capture a later-turn replay frame that visibly contains river rows 1 and
   preferably 2.
2. Capture a horizontal riichi discard.
3. Capture populated top and left meld zones, because their candidate regions
   were not confirmed in the first frame.
4. Add explicit per-slot regions and independently transcribed tile truth.
5. Only after labeled static accuracy passes, add stable frame-to-frame append
   tracking and conservative correction handling.
