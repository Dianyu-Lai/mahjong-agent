# M45: Golden Coverage for Decision Pipeline

**Status: complete (2026-07-15).**

## Background

M20 golden QA predates M41-M44. `normalize_review_report_for_snapshot()` only
keeps counts, shanten, waits, ukeire, and engine status totals. Existing
expected review snapshots assert only actor/event/step/issue counts. Therefore
golden QA can remain green even if discard candidates, red-five matching, or
actual-action linkage regress.

## Goal

Make the existing curated replay fixtures authoritative regression evidence for
the new decision pipeline.

## Stable review snapshot additions

```text
discard_options
recommendation_shape
actual_actions
per-step event action / candidate count / top candidates / match
```

## Stable decision-point snapshot

For each point retain only deterministic semantic fields:

```text
schema and relevant summary counts
sequence / event type / actor / shanten
recommendation and bounded shape options
recommendation_shape_match
event_action / actual_action
actual_shape_match / engine_actual_match
```

## Required work

1. Extend review snapshot normalization with M41-M44 fields.
2. Add decision-point snapshot normalization.
3. Build the decision-point index during each golden case.
4. Compare optional `expected/decision_points_snapshot.json`.
5. Add explicit expectations for all three included fixtures.
6. Add a mutation test that proves decision-pipeline regressions fail QA.
7. Preserve unstable-field filtering and expected-subset semantics.

## Non-goals

* full artifact byte snapshots;
* generated metadata or timing fields;
* quality labels or gameplay evaluation;
* new runtime features.

## Validation

```text
python -m pytest tests/test_golden_qa.py
python -m mahjong_agent.review.review_cli qa-golden --pretty
python -m pytest
npm run build
cargo test
```

## Result

All three curated fixtures now carry focused review and decision-point
snapshots. They cover candidate counts and matched ranks, actual-discard
temporal linkage, red-five kind equivalence, and engine-to-actual comparison.
Expected lists keep strict length and order while their objects use recursive
subset matching, so additive runtime fields do not create snapshot churn.

An intentional mutation of `actual_shape_kind_count` is rejected with a
`decision-points snapshot mismatch`, proving the new fields are enforced.

Final validation:

* targeted golden tests: `10 passed`;
* golden CLI: `3/3 passed`;
* full Python suite: `503 passed, 3 skipped`;
* web production build: passed;
* Rust: `12 passed`;
* `cargo fmt --check`: passed.
