# M58: Wait-Value Estimates

## Status

Complete.

## Goal

Evaluate every visible tenpai wait with the M57 common-yaku lower-bound
kernel, without hiding tile availability, ron/tsumo differences, unsupported
outcomes, or assumptions inside one opaque score.

## Delivered

* a pure `evaluate_wait_values()` boundary over 13-tile tenpai hands;
* remaining visible-copy counts for each wait;
* separate ron and tsumo `HandValueResult` values;
* current-state and closed-hand hypothetical-riichi scenarios;
* retained `invalid`, `no_supported_yaku`, warnings, assumptions, and
  `common_yaku_lower_bound_v0` coverage;
* explicit non-red-five assumption when a suited five is the winning tile;
* integration into `RuleAnalysisResult`, realtime/API view models, agent
  explanation, and the local Web debug workspace;
* a user-facing warning that results are conservative lower bounds, not exact
  full-yaku scoring.

## Boundaries

M58 does not:

* infer ura-dora, ippatsu, rinshan, chankan, haitei/houtei, or unsupported
  hand yaku;
* turn remaining copies and points into an undocumented expected-value score;
* predict draw probability, deal-in probability, or opponent hand value;
* use a hypothetical riichi scenario for an open hand.

## Validation

* focused rule/realtime/view suite: `39 passed`;
* Web production build: passed;
* full Python regression: `583 passed, 3 skipped`;
* `git diff --check`: passed.

## Next product boundary

M59 should join discard efficiency, prospective wait value, and M55 defensive
evidence as explainable multi-objective candidates. It must expose each metric
and preserve a Pareto shortlist instead of presenting one hard-coded scalar as
ground truth.
