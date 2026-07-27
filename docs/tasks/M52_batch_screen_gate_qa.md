# M52: Batch Screen Recognition Gate QA

**Status: complete (2026-07-15).**

## Problem

Regression-checking a screenshot directory required launching the one-shot CLI
once per image. The 15-frame audit used 15 Python processes, repeatedly loaded
the same template library, and took about 13 seconds.

## Goal

Make real screenshot coverage a fast, repeatable command with an automation-
friendly failure status.

## Implementation

* add `--image-dir` to load the recognizer once and inspect all supported images;
* add optional `--recursive` traversal;
* report image/pass/fail/template counts, elapsed time, each recognized hand,
  and exact failed region indices;
* add `--require-all-gates`, which returns exit code 1 if any case fails;
* reject conflicting watch/window/event/output flags;
* keep ordinary one-shot and watch output unchanged.

## Real result

The two historical replay directories report `7/7` and `8/8` all-gate passes
with 49 templates. Run in parallel, wall-clock time was about 2.5 seconds versus
about 13 seconds for the earlier per-image process loop.

Reported per-image time includes PNG open/decode and is not the same metric as
the M51 in-memory live-frame matcher benchmark.

## Validation

* targeted screen/analysis suite: `60 passed`;
* real directory QA: `15/15` passed with exit code 0;
* Python: `523 passed, 3 skipped`;
* web production build: passed;
* Rust: `12 passed`;
* `cargo fmt --check`: passed.
