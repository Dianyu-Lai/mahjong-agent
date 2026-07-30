# M54: Canonical Template Coverage Audit

**Status: complete (2026-07-17).**

## Goal

Distinguish positional template-file growth and historical-frame success from
actual canonical tile-face coverage, then make the missing set reproducible.

## Implementation

* add `--template-audit` to the screen recognizer CLI;
* normalize supported aliases through `Tile` to 37 canonical faces;
* report file count, present/missing labels, coverage percentage, and `empty`;
* embed the same coverage object in directory QA reports;
* add `docs/DEVELOPMENT_STATUS_2026-07-17.md` with evidence-backed readiness,
  limitations, and P0-P3 priorities.

## Real result

The local library has 49 files but covers 18/37 canonical faces (`48.65%`),
plus `empty`. The exact missing list is recorded in the status document.

M60-4 later found that this audit correctly counted filenames but could not
validate their semantic labels. Four souzu labels were corrected; the current
58-file library still covers 18/37 faces, but with a different, visually
verified present/missing set.

## Validation

* targeted screen/analysis suite: `62 passed`;
* real `--template-audit` output: 18/37, 48.65%, `empty` present;
* directory QA embeds the same coverage object;
* Python: `525 passed, 3 skipped`;
* web production build: passed;
* Rust: `12 passed`;
* `cargo fmt --check`: passed.
