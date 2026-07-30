# M60-3 Real Passive Calibration

## Goal

Turn saved real client frames into a versioned, independently replayable
calibration result. Passing confidence gates alone is not treated as tile-label
accuracy, and missing table context must not unlock point or defense advice.

## M60-4 correction

The initial M60-3 transcript copied four incorrect souzu labels from the old
template library. Saved crop inspection later proved that the visible run was
`6s 7s 8s 9s`, not `3s 0s 6s 7s`.

M60-4 corrected the template filenames and this manifest, then regenerated and
re-verified all artifacts. The hashes below are the corrected current values;
the earlier published hashes are obsolete.

## Delivered

* `screen_calibration_manifest_v1` freezes:
  * session and source metadata;
  * recognizer config and image root;
  * analysis and stability settings;
  * optional observed context;
  * per-frame expected slot labels, including `empty`.
* `screen_calibration_report_v1` binds:
  * manifest, recognizer config, every template, every screenshot, optional
    context, and observation recording by SHA-256;
  * confidence-gate pass rate;
  * labeled-frame exact-match rate and per-slot accuracy;
  * stable-observation emission behavior;
  * analysis status, context confidence, and capability availability.
* report verification:
  * validates the report self-hash and every bound evidence hash;
  * reloads the frozen recognizer and reruns every screenshot;
  * compares every recognized slot and gate result;
  * verifies and deterministically re-analyzes the bound
    `passive_observation_recording_v1`.
* screen payload building and stabilization now live in a shared observation
  pipeline used by both live recognition and calibration.

Existing report and recording paths remain protected unless
`--overwrite-calibration-output` is explicit.

## Real calibration result

The committed manifest
`packages/py-core/examples/screen_calibration_manifest.riichi-city-replay-20260625.json`
references the ignored local 2586x1530 Riichi City replay evidence.
The seven contact sheets were visually transcribed on 2026-07-30.

Result:

* 7/7 recognition gates passed;
* 7/7 labeled frames were exact matches;
* 98/98 slots matched, including occupied and `empty` draw slots;
* 7/7 hand analyses were ready and replay-verified;
* tile efficiency was available for all seven;
* scoring and defense were unavailable for all seven;
* round, score, dora, and public-event coverage was 0/7;
* context confidence remained `shape_only` for all seven;
* the two-frame stabilizer would emit one stable changed hand across this
  short ordered sequence.

Artifacts:

* report:
  `packages/py-core/artifacts/screen-calibration/m60-3-riichi-city-replay-20260625.report.json`;
* observation recording:
  `packages/py-core/artifacts/screen-calibration/m60-3-riichi-city-replay-20260625.observations.jsonl`;
* report self-hash:
  `3ad0235c5498eba4ba844ef81ea9621c35d6d43e00341e21f6209cb9584483cf`;
* recording SHA-256:
  `2ae0138d3b8678baf225b59a43531e025c41d6a455b80e1c87b695e331ae8616`.

The artifacts are intentionally ignored because they bind local screenshots
and template files. Repeating the complete generation produced byte-identical
report and recording files.

Final regression:

* focused screen/calibration/recording: 76 passed;
* Python: 625 passed, 3 skipped;
* Rust: 12 passed;
* Rust formatting: passed;
* Web production build: passed (32 modules).

## Commands

Run:

```text
python -m mahjong_agent.sources.screen_recognizer_cli \
  --calibration-manifest examples/screen_calibration_manifest.riichi-city-replay-20260625.json \
  --calibration-report artifacts/screen-calibration/m60-3-riichi-city-replay-20260625.report.json \
  --calibration-recording artifacts/screen-calibration/m60-3-riichi-city-replay-20260625.observations.jsonl
```

Verify later without live capture:

```text
python -m mahjong_agent.sources.screen_recognizer_cli \
  --verify-calibration-report artifacts/screen-calibration/m60-3-riichi-city-replay-20260625.report.json
```

## Safety boundary

This result validates only the seven labeled closed-hand frames and the exact
local template/config inventory. The corrected 58-file library still covers
only 18/37 canonical tile faces. It does not establish general live-game accuracy,
open-hand geometry, dora/round/score recognition, opponent discard tracking,
or Mortal-level decision quality.

Unavailable context remains unavailable. No score, point, or deal-in claim is
derived from own-hand pixels.

## Next gates

1. Run a bounded current-client session and retain failed frames for the 19
   missing canonical faces.
2. Collect and label at least one open-hand layout before enabling it.
3. Calibrate dora, round/seat, score, and opponent public-event fields
   separately; each field must carry explicit coverage.
4. In parallel, begin T3 only after a permitted representative human/expert
   corpus has source rights and whole-game split provenance.
