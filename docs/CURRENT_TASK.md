# Current Task: M57 Winning Context and Common-Yaku Lower Bound

Active task file: `docs/tasks/M57_winning_context_common_yaku.md`

## Status

M57 is complete.

## Goal

Add explicit winning context, hand decomposition, supported common yaku, and
fu calculation over the M56 payment kernel.

## Delivered

* explicit ron/tsumo, dealer, wind, riichi, honba, kyotaku, dora, and rule
  context;
* recursive standard-hand decomposition plus chiitoitsu;
* common-yaku lower-bound evaluation with exact supported fu;
* highest supported result across decomposition and winning-placement choices;
* configurable open tanyao, kiriage mangan, and double-wind pair fu;
* structured rejection for malformed counts, impossible copies, open riichi,
  absent winning tiles, incomplete hands, and no supported yaku;
* concealed kans remain closed but cannot satisfy pinfu.

## Validation

* focused hand-value/scoring suite: `45 passed`;
* full Python regression: `578 passed, 3 skipped`;
* `git diff --check`: passed.

## Next product boundary

M58 should evaluate every tenpai wait under explicit ron and tsumo contexts,
retaining unsupported reasons and the lower-bound coverage label.
