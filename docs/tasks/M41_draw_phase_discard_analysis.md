# M41: Draw-Phase Discard Shape Analysis

## Background

`RuleAnalyzer` currently runs `find_waits()` whenever combined shanten is zero.
That is valid for a 13-tile effective hand, but not after a normal draw. A
14-tile hand passed to `find_waits()` receives another candidate tile and can
therefore report pseudo-waits based on an invalid 15-tile shape.

Fixed melds make raw concealed length insufficient for phase detection. The
effective shape count is:

```text
len(concealed_hand) + 3 * fixed_meld_count
```

This gives 13 after a discard and 14 after a draw for chi, pon, and all kan
forms.

## Goal

Analyze the draw phase by enumerating legal shape-level discards and evaluating
the resulting 13-tile effective hand.

## Data model

Each discard option contains:

* the exact mjai tile to discard, preserving red-five identity;
* resulting combined shanten and best hand types;
* resulting waits when tenpai;
* resulting ukeire when one-shanten or worse;
* total effective remaining tiles for deterministic comparison.

This is shape analysis only. It does not claim that the first option is best
after hand value, yaku, defense, or table context.

## Required work

1. Add a pure discard-analysis function under `rules/`.
2. Deduplicate identical physical discard labels while preserving red versus
   non-red fives as separate options.
3. Count the hypothetical discarded tile as visible for remaining-tile math.
4. Sort by lower shanten, higher effective count, tile kind, then red status.
5. Add `discard_options` to `RuleAnalysisResult` and serialization.
6. Use waits/ukeire only in the 13-tile effective phase.
7. Update explanations and the web-debug readable panel.
8. Cover closed hands, fixed melds, red fives, visibility, and replay draw
   transitions with tests.

## Non-goals

* strategic discard judgment;
* scoring, yaku, defense, or danger;
* engine recommendation replacement;
* screen-event inference or live capture;
* training mistake labels.

## Validation

```text
cd packages/py-core
python -m pytest
python -m mahjong_agent.replay.analyze examples/simple_round.jsonl --actor 0

cd ../../apps/web-debug
npm run build

cd ../../packages/rust-core
cargo test
```

## Implementation results

Python and Rust now use effective tile count to select the analysis phase.
Draw-phase results contain deterministic discard options, while top-level
waits and ukeire remain empty until a valid post-discard hand is evaluated.
The local web-debug panel displays the first eight shape candidates.

The Python reference micro-benchmark for a representative 14-tile hand runs in
approximately 10.5 ms per full discard analysis after cache warm-up. Replay
verification for `simple_round.jsonl` shows the `tsumo` record with zero
top-level waits, fourteen exact discard options, and a structured top option.

Final verification:

```text
Python: 461 passed, 3 skipped
Rust:   12 passed
Web:    Vite production build passed
Replay tsumo: waits=0, ukeire=0, discard_options=14
```
