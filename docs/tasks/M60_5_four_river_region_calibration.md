# M60-5 Four-River Region Calibration

## Status

Phase D static baseline implemented and checkpointed. Focused tests pass; the
full post-change regression remains the first action after resume.

Phase C complete: two real 2586x1530 replay frames now calibrate and
orientation-normalize rows 0-1 of all four rivers, with six explicit slots per
row, plus the two meld zones that were visibly confirmed in the Phase A frame.

Scored tile recognition, river row 2, riichi markers, and complete
four-seat meld coverage remain pending.

## Phase D static recognition baseline

The evaluator binds the truth manifest, slot evidence report, recognizer
config, portable template inventory, and every slot hash. It excludes the one
explicitly occluded tile and keeps template availability separate from model
accuracy.

Current real result on 47 evaluable slots:

* overall top-1: 17/47 (36.17%);
* overall top-3: 18/47 (38.30%);
* empty detection: 15/15 (100%);
* occupied-tile top-1: 2/32 (6.25%);
* occupied labels covered by existing templates: 21/32;
* covered occupied-tile top-1: 2/21 (9.52%);
* original confidence/margin gate passes: 11/47;
* reproducible report hash:
  `5e1e29b7bdac9a07a0601a74438489b83877185009754593ac663500830b7aa8`.

Conclusion: the own-hand template library does not transfer to the river
domain. It can detect empty slots in this frame, but visible tile recognition
is far below any safe live-use threshold. Resume by running the full
regression, then build a separately labeled river template set from accepted
slot crops rather than weakening confidence gates.

## Phase C slot truth

`screen_table_layout_v1` now supports either a compact six-slot grid or six
explicit rectangles in normalized river coordinates. Evidence extraction
writes and hashes every individual slot crop beneath its parent region.

The accepted real truth manifest is:

```text
packages/py-core/examples/
  screen_river_truth.riichi-city-20260801-03.json
```

Its audit records:

* 8 river regions and 48 total slots;
* 32 readable tile slots;
* 15 empty slots;
* 1 explicitly `occluded` bottom discard under the replay marker;
* 47 recognition-evaluable slots;
* source SHA-256
  `0fff148cc737b7d8fcb0da1ffdad0ff5722de1b6c69afcc3e9c16a19c453b33d`;
* layout SHA-256
  `71e7f8e2b8930d8ad38c7cb6d9ded6ac5079af257ad7426cb60770b655801c52`;
* manifest SHA-256
  `257074abb06341e584b1f4e4b5a548acc200bf8052d4983d247948ca52b2b2cd`.

The accepted ignored slot report is:

```text
packages/py-core/artifacts/screen-table-evidence/
  m60-5-late-rivers-riichi-melds-20260801-03-slots-v3/evidence.report.json
```

Visual QA rejected the first equal-width split because perspective caused
side/top tile faces to cross slot boundaries. A second broad-overlap attempt
was improved into the accepted v3 explicit bounds. Those failed local outputs
remain ignored evidence and are not used as the accepted layout.

This phase freezes crop geometry and truth only. It does not report template
accuracy, infer discard chronology, or enable `public_events`.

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
* meld regions prohibited from declaring river rows;
* optional river slots restricted to exactly six normalized in-bounds crops;
* meld regions prohibited from declaring river slots.

`screen_table_layout_cli`:

* crops regions from an immutable source screenshot;
* applies lossless 0/90/180/270-degree normalization;
* protects existing evidence unless overwrite is explicit;
* records source/config/crop SHA-256 values and normalized dimensions;
* writes per-slot crops and hashes when a river declares slots;
* writes `screen_table_region_evidence_v1`.

`screen_river_truth_manifest_v1`:

* requires exact agreement with all slotted river rows;
* validates mjai tile labels plus explicit `empty` and `occluded` states;
* binds the source image, layout, manifest, and summary by SHA-256;
* excludes occluded truth from recognition-evaluable counts.

Example:

```text
python -m mahjong_agent.sources.screen_table_layout_cli \
  --config examples/screen_table_layout.riichi-city-2586x1530.v0.json \
  --image artifacts/screen-capture/m60-5-late-rivers-riichi-melds-20260801-03.png \
  --output-dir artifacts/screen-table-evidence/m60-5-rows0-1
```

## Safety boundary

This phase extracts evidence only. It does not:

* claim automatic labels or tile recognition confidence;
* infer discard chronology from a single frame;
* fabricate mjai events;
* mark `public_events` coverage complete;
* unlock screen-side defense advice.

## Verification

* focused table-layout/truth: 8 passed;
* full Python suite: 640 passed, 3 skipped;
* Rust formatting: passed;
* Rust core: 12 passed;
* Web production build: passed, 32 modules.

## Next capture gates

1. Capture a later-turn replay frame that visibly contains river row 2.
2. Capture a horizontal riichi discard.
3. Capture populated top and left meld zones, because their candidate regions
   were not confirmed in the first frame.
4. Run a static recognizer baseline on the 47 evaluable slots and expand the
   template set only from visually confirmed failures.
5. Only after labeled static accuracy passes, add stable frame-to-frame append
   tracking and conservative correction handling.
