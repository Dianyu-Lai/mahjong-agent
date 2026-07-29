# M60-2 Passive Observation Recording and Replay

## Goal

Turn passive screen recommendations into a calibratable evidence stream
without claiming that screen recognition is an authoritative table-event
source.

## Delivered

* `passive_observation_recording_v1` JSONL writer;
* frozen recognizer configuration, observed context, and analysis options;
* header, context, and per-payload SHA-256 verification;
* contiguous sequence validation;
* deterministic analysis rerun for every recorded observation;
* recognition-gate and context-confidence replay summary;
* CLI support for one-shot and `--watch` recording;
* CLI-only replay that does not need live capture or a recognizer config;
* strict boolean coverage validation for
  `passive_table_observation_v1`.

## Record

```text
python -m mahjong_agent.sources.screen_recognizer_cli \
  --config configs/screen-recognizer.local.json \
  --watch \
  --analyze-hand \
  --observed-context configs/passive-table-observation.local.json \
  --record-observations artifacts/live/observations.jsonl
```

Existing recordings are protected. Replacing one requires the explicit
`--overwrite-observation-recording` flag.

## Replay and verify

```text
python -m mahjong_agent.sources.screen_recognizer_cli \
  --replay-observations artifacts/live/observations.jsonl
```

Success returns `verified: true`, the recording SHA-256, observation count,
gate counts, verified-analysis count, and confidence distribution.

## Safety boundary

The recorder stores exactly what was recognized and exactly which context was
declared. Replay recomputes analysis, but it cannot make incomplete or
incorrect visual observations true. Unknown round, score, dora, or
public-event fields continue to receive zero trust and cannot unlock the
corresponding recommendation dimensions.

## Acceptance evidence

* 32 focused tests passed;
* payload tampering is rejected;
* absent table context replays as `shape_only`;
* the existing full-context fixture still unlocks scoring and defense;
* the full Python suite passes.

