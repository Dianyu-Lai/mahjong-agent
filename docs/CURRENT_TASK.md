# Current Task: M56 Scoring Payment Kernel

Active task file: `docs/tasks/M56_scoring_payment_kernel.md`

## Status

M56 is complete.

## Goal

Provide a deterministic han/fu-to-points and dora-counting kernel without
guessing yaku or winning-hand decomposition.

## Delivered

* dealer/non-dealer ron and tsumo payments;
* mangan through yakuman limits;
* honba and kyotaku accounting;
* chiitoitsu 25-fu input support;
* dora indicator cycling and red-dora counting;
* stable JSON-ready result shape.

## Validation

* focused scoring suite: `24 passed`;
* full Python regression: `557 passed, 3 skipped`;
* `git diff --check`: passed.

## Next product boundary

M57 should add explicit winning context plus a supported-subset yaku/fu
evaluator. Unsupported or ambiguous decompositions must remain explicit rather
than being assigned a guessed score.
