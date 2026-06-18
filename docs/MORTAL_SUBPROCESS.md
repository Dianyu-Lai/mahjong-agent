# Mortal Subprocess Adapter Prototype

M22 adds a generic JSONL subprocess adapter for future Mortal-style engines.
It is a transport prototype, not production Mortal integration.

The adapter does not vendor Mortal, import Mortal code, distribute weights,
download models, or provide legal advice. It treats external engines as
separate local processes and communicates through stdin/stdout JSONL. M23 adds
a small deterministic Mortal-like output normalizer on top of this transport;
it is still not production Mortal integration.

## Flow

```text
mahjong-agent
  -> EngineRequest
  -> subprocess stdin JSONL
  -> subprocess stdout JSONL
  -> EngineResult
  -> RealtimeAgent guardrails
  -> review / regression / QA
```

## Request Protocol

Each request is one JSON object on one line:

```json
{
  "type": "engine_request",
  "request": {}
}
```

The `request` object is produced by `engine_request_to_dict(...)` from the M21
engine contract.

## Response Protocol

The preferred response wraps an M21 result:

```json
{
  "type": "engine_result",
  "result": {
    "ok": true,
    "request_id": "req-1",
    "decision": {
      "request_id": "req-1",
      "engine_name": "mock-mortal-process",
      "engine_version": "fixture",
      "actor": 0,
      "recommended_action": {"type": "dahai", "actor": 0, "pai": "1m"},
      "candidates": [],
      "confidence": null,
      "diagnostics": {"status": "ok"}
    },
    "diagnostics": {"status": "ok"}
  }
}
```

For deterministic fixture processes, the adapter also accepts a simplified
response:

```json
{
  "ok": true,
  "recommended_action": {"type": "dahai", "actor": 0, "pai": "1m"},
  "candidates": []
}
```

M23 also accepts a documented Mortal-like raw response and normalizes it through
`mahjong_agent.engines.mortal_normalize`:

```json
{
  "type": "mortal",
  "action": "5m",
  "score": 0.42,
  "candidates": [
    {"action": "5m", "score": 0.42},
    {"action": "2p", "score": 0.31}
  ],
  "metadata": {"model": "fixture-mortal"}
}
```

Supported raw aliases are documented in `MORTAL_OUTPUT_MAPPING.md`. The
normalizer maps valid actions into `EngineResult` / `EngineDecision`, preserves
normalized `EngineCandidate` entries in decision raw metadata, and reports
malformed fields as diagnostics instead of raising.

Responses must be one JSON object per line. Multi-line JSON and interactive
prompts are unsupported.

## Failure Mapping

External process failures become `EngineResult` diagnostics:

```text
missing executable        -> unavailable
startup failure           -> unavailable
request timeout           -> timeout
process exits early       -> engine_error
malformed JSON response   -> engine_error
missing result fields     -> engine_error
broken stdin pipe         -> engine_error
unsupported response type -> unsupported
unusable raw response     -> invalid_response
partially valid raw output -> warning
```

Normal subprocess failures should not crash replay or review. They should
return `EngineResult.ok=false`, `decision=null`, and a clear diagnostics error.

## Fixture

Tests use:

```text
packages/py-core/tests/fixtures/engines/mock_mortal_process.py
```

Modes:

```bash
python tests/fixtures/engines/mock_mortal_process.py --mode ok
python tests/fixtures/engines/mock_mortal_process.py --mode full
python tests/fixtures/engines/mock_mortal_process.py --mode malformed
python tests/fixtures/engines/mock_mortal_process.py --mode sleep
python tests/fixtures/engines/mock_mortal_process.py --mode exit
python tests/fixtures/engines/mock_mortal_process.py --mode mortal_raw_ok
python tests/fixtures/engines/mock_mortal_process.py --mode mortal_raw_aliases
python tests/fixtures/engines/mock_mortal_process.py --mode mortal_raw_candidates_only
python tests/fixtures/engines/mock_mortal_process.py --mode mortal_raw_missing_action
python tests/fixtures/engines/mock_mortal_process.py --mode mortal_raw_bad_candidate
python tests/fixtures/engines/mock_mortal_process.py --mode mortal_raw_nonfinite_score
python tests/fixtures/engines/mock_mortal_process.py --mode mortal_raw_empty
```

The fixture is local, deterministic, and does not import project internals.

## Engine Config

The factory accepts:

```json
{
  "kind": "mortal_subprocess",
  "command": ["python", "tests/fixtures/engines/mock_mortal_process.py", "--mode", "ok"],
  "timeout_s": 1.0
}
```

`mortal-subprocess` is also accepted as an alias. Like other external process
engines, this remains local/debug-only and is gated in API contexts by
`MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1`.

## Local Runtime Harness

M26 adds a small config/preflight/smoke layer on top of this adapter:

```bash
python -m mahjong_agent.review.review_cli mortal-preflight --config ../../configs/mortal.local.json --pretty
python -m mahjong_agent.review.review_cli mortal-smoke --config ../../configs/mortal.local.json --pretty
```

The harness checks local setup before starting the subprocess, including
`MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE`, executable path, cwd, optional
`weights_path`, and timeout values. The smoke command then sends one stable
`EngineRequest` through this adapter and prints the resulting `EngineResult`.

See `MORTAL_RUNTIME.md` for the config shape and issue codes.

M27 adds `mortal-profile`, `--redact`, `--output`, and
`MAHJONG_AGENT_MORTAL_RUNTIME_CONFIG` fallback for local manual setup reports.
See `MORTAL_WRAPPER_PROFILE.md`.

## Akagi-Style mjai Bot Path

For bots that speak the mjai event-history protocol directly, use the existing
`mjai-process` adapter instead of `mortal_subprocess`. Akagi v3 bot packages
run as standalone subprocesses and communicate over JSONL stdin/stdout:

```text
stdin:  one JSON array of mjai events per line
stdout: one mjai reaction object per line
```

Smoke example:

```bash
python -m mahjong_agent.engines.mortal_smoke_cli --replay examples/simple_round.jsonl --actor 0 --engine-kind mjai-process --lifecycle one-shot --timeout 10 --cwd E:/mjai-bots/mortal --command "python E:/mjai-bots/mortal/bot.py"
```

Use `--cwd` for directory-based bots such as Akagi-MjaiBot-Mortal so adjacent
files like `mortal.pth`, `libriichi.pyd`, or `settings.toml` can be resolved.
See `AKAGI_MJAI_BOT.md`.

## Non-goals

M22/M23/M26/M27 do not implement real Mortal production integration, weight
loading or download, installation automation, platform adapters, live capture,
scoring, yaku validation, frontend UI, training generation, or LangChain
behavior. M23 only normalizes documented raw JSON shapes that a local
subprocess may emit. M26 only validates local setup and runs a one-request
smoke check. M27 only adds redacted local setup profiles and report saving.
