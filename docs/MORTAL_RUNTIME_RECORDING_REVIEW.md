# Mortal Runtime Recording Review

M28 adds a local replay-to-recording bridge for a user-provided
Mortal-compatible JSONL wrapper.

It combines existing pieces:

```text
M27 runtime config
  -> M26 preflight
  -> MahjongSession
  -> SessionRecorder
  -> M18 review / regression
  -> M24 engine snapshots
  -> M25 structured issues
  -> M19 self-diff
```

This is local replay/debug tooling only. It is not live capture, a platform
adapter, production Mortal integration, scoring, yaku validation, or training
question generation.

## CLI

From `packages/py-core`:

```bash
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 \
python -m mahjong_agent.review.review_cli mortal-recording-review \
  --config ../../configs/mortal.local.json \
  --replay examples/simple_round.jsonl \
  --recording-root ../../recordings \
  --pretty
```

`MAHJONG_AGENT_MORTAL_RUNTIME_CONFIG` can be used instead of `--config`.

Redacted report saving:

```bash
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 \
python -m mahjong_agent.review.review_cli mortal-recording-review \
  --config ../../configs/mortal.local.json \
  --replay examples/simple_round.jsonl \
  --recording-root ../../recordings \
  --redact \
  --output ../../reports/mortal-recording-review.json \
  --pretty
```

## Report

The report contains:

```text
ok
preflight
recording
review
regression
engine_snapshots
issues
issues_summary
self_diff
events_applied
analysis_errors
```

If preflight fails, no subprocess is started and no recording directory is
created. The report still contains structured issues explaining the setup
failure.

## Artifacts

Successful runs create normal M17 recording artifacts under the selected
recording root:

```text
recordings/
  <recording_id>/
    manifest.json
    events.jsonl
    steps.jsonl
```

Those artifacts can be inspected with existing review CLI commands:

```bash
python -m mahjong_agent.review.review_cli summarize recordings/<recording_id> --pretty
python -m mahjong_agent.review.review_cli regression recordings/<recording_id> --pretty
python -m mahjong_agent.review.review_cli engine-snapshot recordings/<recording_id> --pretty
python -m mahjong_agent.review.review_cli issues recordings/<recording_id> --pretty
python -m mahjong_agent.review.review_cli decision-points recordings/<recording_id> --pretty
```

Saved M28 reports can also be converted into M29 decision point indexes:

```bash
python -m mahjong_agent.review.review_cli decision-points-report reports/mortal-recording-review.json --pretty
```

## Optional Manual Test

The test suite includes a skipped-by-default manual hook marked
`mortal_runtime_recording_manual`. It requires:

```bash
MAHJONG_AGENT_MORTAL_RUNTIME_CONFIG=../../configs/mortal.local.json
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1
```

Normal tests use deterministic fixture subprocesses and do not require real
Mortal or any model files.
