# M19: Recording Review Diff and Baseline Comparison v0

## Goal

Build a deterministic review diff layer on top of the M18 recording review/report system.

M18 can summarize and validate a single recording.

M19 should compare two recordings or two review reports and produce a structured diff report for regression diagnosis.

This is a backend review/debug task, not a product UI task.

## Background

The project already has:

- recording artifacts:
  - `manifest.json`
  - `events.jsonl`
  - `steps.jsonl`
- `mahjong_agent.review`
- structured review report
- regression check
- review CLI:
  - `summarize`
  - `regression`
  - `report`
- session-scoped review/regression API

M19 should reuse the existing M18 loader and report pipeline wherever possible.

## Required Features

### 1. Review diff model

Add a small structured diff model.

Suggested shape:

```python
@dataclass(frozen=True, slots=True)
class ReviewDiffItem:
    severity: str
    path: str
    baseline: object
    candidate: object
    message: str


@dataclass(frozen=True, slots=True)
class ReviewDiffReport:
    ok: bool
    changed: bool
    breaking_change_count: int
    warning_count: int
    info_count: int
    diffs: list[ReviewDiffItem]

The exact implementation can follow the existing M18 style.

ok should be False when there is at least one breaking diff.

2. Compare two recording directories

Support:

python -m mahjong_agent.review.review_cli diff <baseline_recording_dir> <candidate_recording_dir>

The command should:

Load both recording directories.
Generate review reports using the existing M18 report pipeline.
Compare stable report fields.
Output JSON.

Support pretty output:

python -m mahjong_agent.review.review_cli diff <baseline_recording_dir> <candidate_recording_dir> --pretty
3. Optional report-file comparison

If clean and simple, also support:

python -m mahjong_agent.review.review_cli diff-reports <baseline_report.json> <candidate_report.json> --pretty

This is optional. Do not overcomplicate M19 for this.

Fields to Compare

Compare stable, high-value fields only.

Recommended fields:

event_count
step_count
actor
manifest/session metadata where stable
engine summary
shanten summary
waits summary
ukeire summary
engine validation counts
structural issue counts
regression-compatible status

Do not do byte-for-byte comparison of serialized steps.jsonl.

The diff should answer:

Did the candidate recording/review behavior meaningfully change from the baseline?
Severity Rules

Use a simple deterministic severity model:

breaking
warning
info

Suggested rules:

breaking

Use breaking for changes that likely indicate regression or incompatible behavior:

event count changed
step count changed
actor changed
structural issue count increased
engine invalid/error/unavailable count increased
regression status changed from pass to fail
warning

Use warning for analysis-result changes that may be legitimate but need inspection:

shanten summary changed
waits summary changed
ukeire summary changed
recommendation summary changed if available
engine candidate count changed
info

Use info for non-critical metadata differences:

session id changed
recording timestamp changed
engine metadata changed but no validation issue increased
manifest metadata changed without behavioral impact
Output Example

Example output:

{
  "ok": false,
  "changed": true,
  "breaking_change_count": 1,
  "warning_count": 2,
  "info_count": 1,
  "diffs": [
    {
      "severity": "breaking",
      "path": "event_count",
      "baseline": 8,
      "candidate": 9,
      "message": "Event count changed."
    },
    {
      "severity": "warning",
      "path": "shanten_summary.min_shanten",
      "baseline": 2,
      "candidate": 3,
      "message": "Minimum shanten changed."
    }
  ]
}

Identical recordings should produce:

{
  "ok": true,
  "changed": false,
  "breaking_change_count": 0,
  "warning_count": 0,
  "info_count": 0,
  "diffs": []
}
Suggested Module Layout

Prefer keeping the feature inside the existing review package.

Possible files:

packages/py-core/mahjong_agent/review/diff.py
packages/py-core/mahjong_agent/review/review_cli.py
packages/py-core/tests/test_review_diff.py

Do not create a new top-level package unless necessary.

CLI Requirements

Extend the existing review CLI.

Required command:

python -m mahjong_agent.review.review_cli diff <baseline_recording_dir> <candidate_recording_dir> --pretty

Behavior:

default output is compact JSON
--pretty outputs indented JSON
malformed or missing recording artifacts should fail clearly
reuse M18 error behavior where possible
API Scope

M19 should be CLI-first.

Only add API support if it is very clean and does not introduce unsafe arbitrary path behavior.

Acceptable to skip API support in M19 and document:

Review diff is CLI-first in M19.
API support is deferred.

Do not add awkward path-based API behavior just to expose this feature.

Tests

Add focused tests.

Required test cases:

identical recordings produce:
ok=true
changed=false
empty diffs
event count mismatch produces:
ok=false
at least one breaking diff
step count mismatch produces:
ok=false
at least one breaking diff
actor mismatch produces:
ok=false
at least one breaking diff
structural issue count increase produces:
breaking diff
engine validation invalid/error count increase produces:
breaking or warning diff, consistently documented
shanten/waits/ukeire summary change produces:
warning diff
CLI diff returns valid JSON
CLI diff --pretty returns valid pretty JSON
missing or malformed artifacts behave consistently with M18 review loader behavior

Use small temporary recording directories or existing fixtures.

Do not require real Mortal.

Do not require external services.

Docs

Update:

docs/RECORDING_REVIEW.md
docs/ARCHITECTURE.md
packages/py-core/README.md

Document:

what review diff is
what it compares
what it intentionally does not compare
CLI examples
severity meanings
how to use it for regression diagnosis
Non-goals

Do not implement:

live capture
Mahjong Soul adapter
Tenhou adapter
Tauri
polished product UI
scoring
yaku validation
production real Mortal integration
Mortal weight download
training question generation
LangChain behavior

Do not move platform logic into state/rules/agent.

Do not rewrite M18 review/report unnecessarily.

Validation

Run:

cd packages/py-core
python -m pytest

If frontend was not touched, do not run web-debug build.

If frontend is touched unexpectedly, explain why and run:

cd apps/web-debug
npm run build

---

`docs/CURRENT_TASK.md` 放这个：

```markdown
# Current Task

Active task file:

docs/tasks/M19_recording_review_diff.md

Codex should read this file and implement it only.

Do not modify completed task files.