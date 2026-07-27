# Current Task: M58 Wait-Value Estimates

Active task file: `docs/tasks/M58_wait_value_estimates.md`

## Status

M58 is complete.

## Goal

Evaluate each tenpai wait under explicit ron and tsumo contexts while
preserving remaining copies, unsupported outcomes, assumptions, and the M57
lower-bound label.

## Delivered

* pure per-wait evaluation over 13-tile tenpai hands;
* separate ron and tsumo lower-bound values;
* current and legal hypothetical-riichi scenarios;
* remaining visible copies, warnings, unsupported reasons, and assumptions;
* realtime/API view integration and explanatory Web display.

## Validation

* focused rule/realtime/view suite: `39 passed`;
* Web production build: passed;
* full Python regression: `583 passed, 3 skipped`;
* `git diff --check`: passed.

## Next product boundary

M59 should expose explainable multi-objective discard candidates that retain
efficiency, prospective value, and per-opponent safety as separate metrics.
