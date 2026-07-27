# M57: Winning Context and Common-Yaku Lower Bound

**Status: complete (2026-07-27).**

## Goal

Turn the M56 payment kernel into a conservative automatic hand-value result
without implying full rules coverage.

## Scope

* explicit winning tile, ron/tsumo, dealer, seat wind, round wind, riichi,
  honba, kyotaku, and dora context;
* standard four-set-one-pair decomposition with fixed melds;
* chiitoitsu detection;
* riichi, menzen tsumo, tanyao, yakuhai, pinfu, iipeikou/ryanpeikou, toitoi,
  honitsu, chinitsu, and honroutou;
* wait, pair, triplet, kan, open/closed, ron, and tsumo fu;
* select the highest supported result across valid decompositions;
* configurable open tanyao, kiriage mangan, and double-wind pair fu;
* explicit incomplete/no-supported-yaku statuses.

## Boundary

The result is `common_yaku_lower_bound_v0`, not full Japanese scoring. Missing
yaku can only increase the true value; dora never establish a yaku. Callers
must preserve the warning and must not present the result as an exact final
score until full yaku coverage is implemented.

Malformed effective tile counts, more than four physical copies, open-hand
riichi, a winning tile absent from the concealed hand, and incomplete hands
return structured non-scoring results. A concealed kan preserves menzen but
prevents pinfu.

## Validation

* focused hand-value/scoring suite: `45 passed`;
* full Python regression: `578 passed, 3 skipped`;
* `git diff --check`: passed.
