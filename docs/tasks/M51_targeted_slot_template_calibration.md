# M51: Targeted Slot Template Calibration

**Status: complete (2026-07-15).**

## Problem

The calibration CLI mapped labels only to the first N hand regions. Adding one
missing slot variant therefore required relabeling and potentially rewriting a
whole hand prefix. Historical real frames exposed the cost: 13 of 15 failed the
gate, usually only at slot 3.

## Goal

Allow safe calibration of exact hand slots and use confirmed replay frames to
improve local coverage without lowering recognition gates.

## Implementation

* add `--region-indices` with zero-based exact slots;
* require a one-to-one label/index mapping;
* reject duplicate, malformed, or out-of-range indices;
* preserve original slot numbers in `label__slotN.png` filenames;
* retain canonical creation when a label has no portable base;
* flush calibration JSON immediately.

## Real calibration result

Confirmed from visible tile faces and sorted hand order:

* slot 3: `5p__slot3.png`;
* slot 11: `N.png` and `N__slot11.png`;
* draw slot 13: `4p__slot13.png`.

These local ignored templates increased all-gate coverage across 15 existing
replay frames from `2/15` to `15/15`. Thresholds remain confidence `0.90` and
margin `0.02`.

With 49 templates, a 100-frame benchmark on the known real-table screenshot
measured `46.35 ms/frame` (`21.57 fps`), preserving M48 performance.

## Validation

* targeted screen/template suite: `58 passed`;
* real replay-frame batch: `15/15` passed all gates;
* Python: `521 passed, 3 skipped`;
* web production build: passed;
* Rust: `12 passed`;
* `cargo fmt --check`: passed.
