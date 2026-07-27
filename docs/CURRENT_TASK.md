# Current Task: M55 Opponent Discard Safety Evidence

Active task file: `docs/tasks/M55_opponent_discard_safety_evidence.md`

## Status

M55 is complete.

## Goal

Add deterministic per-opponent defensive evidence to every draw-phase discard
option in the authoritative mjai analysis path. Keep genbutsu separate from
weaker suji and visibility heuristics, and do not claim calibrated deal-in
probabilities.

## Delivered

* every draw-phase discard option has evidence against all three opponents;
* riichi and open opponents become priority threats;
* red-five-equivalent genbutsu and fourth copies are `confirmed_safe`;
* simple/double suji and honor visibility remain weaker evidence;
* API/view serialization and the Web debug option list expose the result;
* explanations mention the top shape discard's priority safety.

## Validation

* focused defense/rule/agent/view suite: `40 passed`;
* full Python regression: `533 passed, 3 skipped`;
* Web production build: passed.

## Next product boundary

M56 should introduce a bounded hand-value/scoring kernel before attempting
value-aware discard ranking. Passive screen mode still needs opponent discard,
call, round, and dora observation before M55 can power in-client defense.
