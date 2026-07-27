# M40: Fixed-Meld Rule Analysis Correctness

## Background

The M2 rule implementation intentionally focused on closed hands. The current
`RuleAnalyzer` passes only `PlayerState.hand` to shanten, wait, and ukeire
functions, so chi, pon, daiminkan, ankan, and kakan melds are not counted as
already-completed sets. This produces incorrect analysis after the first meld.

## Goal

Account for fixed melds in standard-hand shape analysis without coupling the
rules package to mutable state objects.

## Design

Rule functions accept a keyword-only `fixed_melds` count. Standard shanten
uses the count as completed melds and reduces the number of concealed meld
slots accordingly. Chiitoitsu and kokushi are unavailable whenever
`fixed_melds > 0`, including after an ankan. `RuleAnalyzer` owns the small
adapter from `len(player.melds)` to the pure rule functions.

The rules package deliberately accepts a count rather than `Meld` objects so
it remains independent of state and protocol layers.

## Required work

1. Add validated `fixed_melds` support to normal and combined shanten.
2. Ensure special hands cannot win combined-shanten selection after a meld.
3. Pass the same count through wait and ukeire candidate evaluation.
4. Update `RuleAnalyzer` to use the player's meld count.
5. Add regression tests for complete, tenpai, one-shanten, waits, remaining
   counts, open melds, and concealed kan.
6. Preserve every existing closed-hand result and public default.
7. Update README and architecture limitations.

## Non-goals

* scoring or yaku validation;
* checking whether a completed shape has a valid yaku;
* legal call generation;
* exhaustive formal proof of the shanten algorithm;
* Rust integration or replacement;
* UI or live capture changes.

## Validation

```text
cd packages/py-core
python -m pytest
python -m mahjong_agent.replay.runner examples/simple_round.jsonl
python -m mahjong_agent.replay.analyze examples/simple_round.jsonl --actor 0
```

## Implementation results

Python and Rust now both count each chi, pon, daiminkan, ankan, or kakan as one
fixed set during standard-hand analysis. Closed-hand APIs keep their original
defaults. Wait and ukeire candidate calculations carry the same fixed-meld
count, and visible meld tiles continue to reduce remaining tile counts through
the existing table visibility model.

Special-hand fields use a stable unavailable sentinel after a fixed meld so
chiitoitsu or kokushi cannot incorrectly win combined-shanten selection.

Final verification:

```text
Python: 453 passed, 3 skipped
Rust:   9 passed
Replay runner: Replayed 8 events. Last event: dora.
Replay analyzer: completed successfully for examples/simple_round.jsonl
Rust formatting: cargo fmt -- --check passed
```
