# M56: Scoring Payment Kernel

**Status: complete (2026-07-27).**

## Goal

Provide a deterministic and testable han/fu-to-points kernel before attempting
automatic yaku decomposition or value-aware discard recommendations.

## Scope

* standard dealer/non-dealer ron payments;
* dealer/non-dealer tsumo splits;
* mangan, haneman, baiman, sanbaiman, kazoe yakuman, and explicit yakuman;
* honba and kyotaku accounting;
* 25-fu chiitoitsu input support;
* dora-indicator cycling and red-dora counting;
* JSON-ready stable results.

## Boundary

The caller must supply resolved han and fu. This milestone does not infer yaku,
fu, winning shape, ron/tsumo context, or whether a hand has at least one yaku.
It therefore cannot yet rank discards by expected points.

## Validation

* focused scoring suite: `24 passed`;
* full Python regression: `557 passed, 3 skipped`;
* `git diff --check`: passed.
