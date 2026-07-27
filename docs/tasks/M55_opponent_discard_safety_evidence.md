# M55: Opponent Discard Safety Evidence

**Status: complete (2026-07-27).**

## Goal

Add a deterministic, explainable defense baseline to the authoritative mjai
analysis path without presenting heuristics as exact deal-in probabilities.

## Scope

* evaluate every draw-phase discard option against each opponent;
* report riichi/open/none threat context;
* identify genbutsu using red-five kind equivalence;
* report simple and double suji as weak/strong evidence;
* report honor visibility and the fully accounted fourth copy;
* prioritize riichi and open opponents while retaining all three opponents;
* serialize the result through the existing rule-analysis/API view.

## Safety boundary

`confirmed_safe` is reserved for genbutsu and a fourth fully accounted tile
copy. Suji and honor visibility remain evidence labels, not promises of safety.
The module does not yet model matagi, ura-suji, one-chance, kabe combinations,
hand value, opponent style, or calibrated deal-in probability.

The passive own-hand screen recognizer cannot use this result until opponent
discards and calls are observed or an authoritative platform event source is
connected. Replay, manual mjai, local live mjai, and engine-review paths can use
it immediately.

## Validation

* focused defense/rule/agent/view suite: `40 passed`;
* full Python regression: `533 passed, 3 skipped`;
* Web production build: passed.
