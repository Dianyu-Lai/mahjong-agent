# M49: Automatic Fixed-Meld Inference for Live Hand Analysis

**Status: complete (2026-07-15).**

## Problem

The passive screen watcher previously defaulted to `--fixed-melds 0`. After a
chi, pon, or kan, the visible concealed hand becomes 10/11, 7/8, 4/5, or 1/2
tiles. A long-running game test then returned `not_ready` unless the process was
restarted with a different manual value.

## Goal

Keep passive analysis useful across closed and open-hand tile counts without a
manual process restart, provided the configured regions still capture the
concealed slots. Remain explicit when a transient frame cannot determine a
legal hand shape.

## Implementation

* infer 0-4 fixed melds from the stable concealed tile count;
* make CLI `--fixed-melds auto` the default;
* retain `--fixed-melds 0..4` as an explicit override;
* report the inference source in analysis output;
* return `cannot_infer_fixed_melds` for transient 0/3/6/9/12-tile states rather
  than inventing a meld count;
* keep recognition confidence gates and two-frame stabilization unchanged.

## Safety boundary

Tile-count inference does not identify meld tiles, reconstruct mjai calls, or
post live events. It only supplies the fixed-set count already supported by
the deterministic shanten/ukeire/discard analyzer. Open-hand screen geometry
is not yet verified and may still require separate calibrated regions.

## Validation

* screen/analysis targeted suite: `53 passed`;
* existing real-table screenshot: all 14 recognition gates passed, inferred
  zero fixed melds, and preserved the 3-shanten/12-candidate result;
* full Python: `516 passed, 3 skipped`;
* web production build: passed;
* Rust: `12 passed`;
* `cargo fmt --check`: passed.
