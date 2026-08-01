# Passive Live Screen Smoke Runbook

This runbook is for the first Riichi City in-client observation test. It is
passive: no clicks, autoplay, packet decoding, or continuous mjai posting.

## Verified baseline

* Installed client window title: `麻雀一番街`.
* Captured client geometry: `2586x1530`.
* Exact closed-hand regions are stored in
  `packages/py-core/examples/screen_recognizer_config.riichi-city-2586x1530.json`.
* Local starter templates are generated under the ignored
  `packages/py-core/examples/templates/` directory.
* Existing 13-tile and 14-tile replay screenshots pass the full
  screenshot-to-recognition-to-analysis path.
* A real non-table client frame fails all 14 recognition gates and therefore
  produces no analysis recommendation.
* A live replay-table frame passed all 14 gates and matched captured-image
  analysis exactly: 3 shanten and 12 discard-shape candidates.

## First table test

Enter a replay, training table, or game manually and keep the client at
2586x1530. Then run from `packages/py-core`:

```text
python -m mahjong_agent.sources.screen_recognizer_cli \
  --config examples/screen_recognizer_config.riichi-city-2586x1530.json \
  --window-title "麻雀一番街" \
  --watch --analyze-hand --human --top-discard-options 3 \
  --failure-capture-dir artifacts/screen-capture/failures
```

Use `--human` while playing for one immediately flushed status line per stable
hand. Use `--compact` for bounded JSON or omit both flags for the full debug
payload; `--human` and `--compact` are mutually exclusive.

`--failure-capture-dir` is optional. When enabled, each newly emitted gate
failure saves one full frame and prints its absolute path. Repeated identical
failures remain deduplicated; label the saved frame later instead of guessing a
tile during play.

`--fixed-melds auto` is the default. Stable concealed counts infer 13/14 -> 0
melds, 10/11 -> 1, 7/8 -> 2, 4/5 -> 3, and 1/2 -> 4. Use
`--fixed-melds 0..4` only as an explicit override. Transient 0/3/6/9/12-tile
frames remain `not_ready`.

Only changed hands are printed. A usable frame has:

```text
recognition_gate.passed = true
analysis.status = ready
analysis.phase = waiting | draw
```

Stop with Ctrl+C.

Reliable changes require two identical frames by default. Use
`--stable-frames 1` only for diagnostics; failed recognition gates are always
emitted immediately regardless of this setting.

## Four-river region evidence

M60-5 starts table-context calibration separately from own-hand recognition.
Extract and orientation-normalize configured river/meld regions from a saved
frame:

```text
python -m mahjong_agent.sources.screen_table_layout_cli \
  --config examples/screen_table_layout.riichi-city-2586x1530.v0.json \
  --image artifacts/screen-capture/m60-5-late-rivers-riichi-melds-20260801-03.png \
  --output-dir artifacts/screen-table-evidence/m60-5-rows0-1
```

The provisional config currently covers rows 0-1 for all four rivers and the
visibly confirmed bottom/right meld zones. Rotation is 0/270/180/90 degrees
for bottom/right/top/left. Each calibrated river row now has six normalized
slot crops; the report hashes every region and slot. Audit the accepted manual
truth with:

```text
python -m mahjong_agent.sources.screen_river_truth_cli \
  --manifest examples/screen_river_truth.riichi-city-20260801-03.json
```

It does not yet cover river row 2, riichi orientation, or every meld position.
The slot truth is a static calibration input and does not claim live tile or
event recognition.

## Add missing templates

If a visible hand is known but one or more regions fail the gate, capture it:

```text
python -m mahjong_agent.sources.screen_recognizer_cli \
  --window-title "麻雀一番街" \
  --capture-out artifacts/screen-capture/calibration.png
```

Then provide the actual 14 left-to-right labels. Use `empty` for the separated
draw slot when it is unoccupied. `--slot-variants` preserves background and
position variants of the same tile and also writes one portable canonical
template per distinct label:

```text
python -m mahjong_agent.sources.screen_template_cli \
  --config examples/screen_recognizer_config.riichi-city-2586x1530.json \
  --source-image artifacts/screen-capture/calibration.png \
  --labels 1m,2m,3m,4m,5m,6m,7m,8m,9m,E,S,W,N,empty \
  --slot-variants --overwrite
```

To add only known missing slots, pair labels with exact zero-based indices:

```text
python -m mahjong_agent.sources.screen_template_cli \
  --config examples/screen_recognizer_config.riichi-city-2586x1530.json \
  --source-image artifacts/screen-capture/calibration.png \
  --labels 5p,N --region-indices 3,11 --slot-variants
```

This leaves unrelated templates untouched. Use only labels confirmed from the
visible tile face and hand ordering; never calibrate from a guessed match.

When the same tile/slot needs another client-date or background variant, keep
the older evidence and add a provenance tag:

```text
python -m mahjong_agent.sources.screen_template_cli \
  --config examples/screen_recognizer_config.riichi-city-2586x1530.json \
  --source-image artifacts/screen-capture/game_check_20260715.png \
  --labels 6s --region-indices 9 --slot-variants \
  --variant-tag 20260715-game-check
```

After calibration, verify a whole screenshot directory in one process:

```text
python -m mahjong_agent.sources.screen_recognizer_cli \
  --config examples/screen_recognizer_config.riichi-city-2586x1530.json \
  --image-dir artifacts/screen-capture/replay_steps_20260625 \
  --require-all-gates
```

Add `--recursive` for nested directories. With `--require-all-gates`, any
failed frame returns exit code 1 and lists its exact failed region indices.

Raw confidence success does not prove that a frame contains a usable hand.
Use `--require-all-ready` when the directory should contain only stable table
observations:

```text
python -m mahjong_agent.sources.screen_recognizer_cli \
  --config examples/screen_recognizer_config.riichi-city-2586x1530.json \
  --image-dir artifacts/screen-capture/replay_steps_20260625 \
  --require-all-gates --require-all-ready
```

The whole 44-image saved-capture inventory currently has 35 raw-gate passes
but only 18 usable observations. Seventeen non-table/empty-region frames have
invalid concealed counts and nine frames fail confidence gates.

Audit canonical tile-face coverage independently of fixture pass rate:

```text
python -m mahjong_agent.sources.screen_recognizer_cli \
  --config examples/screen_recognizer_config.riichi-city-2586x1530.json \
  --template-audit
```

Fixture success only covers tiles visible in those fixtures. The audit lists
unseen canonical faces that still need real, visually confirmed calibration.

The labels above are syntax examples, not inferred labels. Incorrect labels
poison the template library, so always transcribe the visible hand exactly.

## Recognition gates

Analysis is blocked when either condition fails:

* absolute best-match confidence (`min_confidence`);
* separation between best and second-best tile (`min_margin`).

Multiple files such as `5p__slot4.png` and `5p__slot13.png` are treated as
variants of the same mjai tile and collapsed before ambiguity scoring.

## Current limitations

* The corrected 58-file library covers 18/37 canonical faces:
  `2m 5m 6m 7m 9m 1p 3p 4p 5p 1s 6s 7s 8s 9s E W N C`.
  Missing faces are
  `1m 3m 4m 0m 8m 2p 0p 6p 7p 8p 9p 2s 3s 4s 5s 0s S P F`.
* Starter templates cover only tiles seen in the existing local replay sample;
  live coverage must be expanded incrementally.
* The included geometry is validated for the closed 2586x1530 layout. Automatic
  fixed-meld inference removes the analysis-side restart, but called hands may
  still shift/resize and require separate calibrated regions.
* Effective-tile counts use the own hand only by default. The emitted
  `context_audit` marks point and defense analysis unavailable.
* A calibrated source may add a validated `passive_table_observation_v1`
  overlay through `--observed-context`. Only explicitly complete
  round/scores/dora/public-player fields unlock the corresponding analysis;
  the overlay is not fabricated into an mjai event stream.
* Shape ranking is not a full gameplay recommendation and must not be presented
  as Mortal-strength analysis.

## Record and replay a calibration run

Write every emitted full payload together with the frozen recognizer and
observed-context settings:

```text
python -m mahjong_agent.sources.screen_recognizer_cli \
  --config configs/screen-recognizer.local.json \
  --watch \
  --analyze-hand \
  --observed-context configs/passive-table-observation.local.json \
  --record-observations artifacts/live/observations.jsonl
```

The recording path is protected against accidental overwrite. Use
`--overwrite-observation-recording` only when replacement is intentional.

Replay without capturing a window:

```text
python -m mahjong_agent.sources.screen_recognizer_cli \
  --replay-observations artifacts/live/observations.jsonl
```

Replay verifies the header, context, sequence, and payload hashes, then reruns
the deterministic analysis for every observation. The report includes gate
counts and the number of `shape_only`, `partial`, and `full` analyses. A
successful replay proves deterministic processing of the recorded evidence;
it does not independently validate that the original visual reading was
correct.

## Versioned labeled calibration

Use an ordinary observation recording for an exploratory live run. Once saved
frames have independently transcribed slot labels, freeze them in a
`screen_calibration_manifest_v1` and generate both the evidence report and its
bound recording:

```text
python -m mahjong_agent.sources.screen_recognizer_cli \
  --calibration-manifest examples/screen_calibration_manifest.riichi-city-replay-20260625.json \
  --calibration-report artifacts/screen-calibration/m60-3-riichi-city-replay-20260625.report.json \
  --calibration-recording artifacts/screen-calibration/m60-3-riichi-city-replay-20260625.observations.jsonl
```

Existing outputs are protected. Add `--overwrite-calibration-output` only when
intentionally regenerating the same local evidence.

Verify later:

```text
python -m mahjong_agent.sources.screen_recognizer_cli \
  --verify-calibration-report artifacts/screen-calibration/m60-3-riichi-city-replay-20260625.report.json
```

Verification checks the report self-hash and every manifest/config/template/
image/recording hash. It then reruns screenshot recognition, compares every
slot and gate result, and deterministically reruns the stored hand analysis.

The corrected first real set contains seven 2586x1530 replay frames:

* 7/7 gates passed;
* 7/7 labeled hands and 98/98 slots matched;
* 7/7 analyses replayed;
* all seven remained `shape_only`;
* round/scores/dora/public-event coverage remained 0/7;
* scoring and defense remained unavailable in all seven.

The initial M60-3 transcript inherited incorrect souzu labels from the old
template library. M60-4 corrected the visible run to `6s 7s 8s 9s`, updated
the manifest, and regenerated the report. This is stronger than directory gate
QA, but it is still bounded to the exact labeled images and current 58-file
local template inventory. The library covers only 18/37 canonical tile faces,
so the result must not be generalized to arbitrary live hands.
