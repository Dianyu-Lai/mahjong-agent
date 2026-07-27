# M59: Efficiency, Value, and Defense Fusion

## Status

Complete pending the final full-regression gate.

## Goal

Turn draw-phase shape candidates into an explainable multi-objective shortlist
without presenting incomplete scoring or ordinal defensive evidence as a
calibrated win rate, expected value, or deal-in probability.

## Delivered

* `DiscardDecisionAdvice` alongside the existing shape-only discard options;
* raw and normalized metrics for resulting shanten, effective tiles,
  prospective wait value, and priority-opponent safety;
* configurable normal and threat `FusionWeights`;
* a threat profile when any opponent is riichi or visibly open;
* a Pareto flag and shortlist independent from weighted ordering;
* full per-metric weight and contribution disclosure;
* prospective M58 wait-value scenarios for tenpai-producing discards;
* explicit red/non-red five candidate identity;
* engine-to-advice top and Pareto comparison with exact, same-kind, different,
  or unavailable status;
* realtime/API view integration, explanation text, and Web debug display.

## Default priorities

Normal profile:

* shanten: `4`;
* effective tiles: `2`;
* supported wait-value lower bound: `1`;
* defensive evidence: `1`.

Threat profile:

* shanten: `4`;
* effective tiles: `2`;
* supported wait-value lower bound: `1`;
* defensive evidence: `3`.

Each metric is normalized within the current candidate set before its
configured contribution is calculated. The result is a deterministic,
inspectable ranking aid. It is not a learned policy.

## Value and safety semantics

For a closed hand that can legally declare riichi, value comparison uses the
`riichi_hypothetical` scenario; otherwise it uses `current`. The scalar value
metric is the best supported ron/tsumo `total_gain` lower bound, while full
per-wait outcomes and coverage counts remain attached to the candidate. This
is neither draw-probability-weighted nor a complete expected value.

Safety uses the M55 ordinal evidence order:

`no_evidence < weak_evidence < strong_evidence < confirmed_safe`.

It remains evidence against priority opponents, not a calibrated probability.

## Pareto semantics

A candidate is dominated only when another candidate is no worse in shanten,
effective tiles, supported value, and priority safety, and strictly better in
at least one. A known value and an unknown value are treated as incomparable,
so missing yaku coverage cannot silently become zero.

## Validation

* focused fusion/rule/Agent/view/session/API suite: `72 passed`;
* Web production build: passed;
* full Python regression: `589 passed, 3 skipped`;
* `git diff --check`: passed.

## Next product boundary

T1 should freeze the deterministic observation/action schema and deliver a
small supervised behavior-cloning baseline that emits a deployable
checkpoint plus reproducible dataset and evaluation artifacts on RTX 4060.
