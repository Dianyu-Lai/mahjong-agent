# Worktree Handoff — 2026-07-10

Work was deliberately paused at the user's request. This records the
recoverable state; it does not mean the dirty worktree is ready to commit.

## Repository state

* Branch: `main`, 10 commits ahead of `origin/main`.
* Latest local commit: `166dfde Add live mjai source API and capture recon docs`
  (M37).
* M38-M48 changes are uncommitted. No commit or push was performed.
* Existing capture/screenshot artifacts were preserved and ignored.
* `.gitignore` now covers Python/pytest caches, Rust `target`, and artifacts.
  Tracked cache files shown as modified/deleted should be removed from Git in a
  hygiene commit, not restored as product source.

## Completed implementation in the worktree

### M39 — screen recognizer hardening

Template matching improved from about 206.9 ms/frame (4.8 fps) to 24.2
ms/frame (41.3 fps), about 8.5x. Added `empty.png`, config validation, relative
resource paths, and confidence checks. Continuous/low-confidence posting stays
blocked by design.

### M40 — fixed-meld rule correctness

Python and Rust analyzers accept fixed meld counts. Chi, pon, daiminkan, ankan,
and kakan count as fixed sets. Special-hand paths are disabled after a meld.

### M41 — draw-phase discard analysis

Added Python analysis and Rust parity. Thirteen tiles return waits/ukeire;
fourteen tiles return ranked discard options. Prospective discards count as
visible and red/non-red fives remain distinct. Measured full analysis was about
10.5 ms. Serialization, explanations, session view, and web UI were extended.

### M42 — recording discard summaries

Review output stores eight detailed candidates, a total count, and keys for all
candidates. Decision-point/report/diff/issue/UI data were extended. Added
stable issue key `review.invalid_discard_option`.

### M43 — engine recommendation shape cross-reference

Added `exact`, `kind`, `unmatched`, `not_available`, and `not_applicable`
matching, including red-five equivalence. Results flow through reports,
decision points, diffs, and UI. Matches describe correspondence, not quality.

### M44 — actual-discard temporal linkage

Added review event actions and actual-action summaries. Decision-point schema
v2 conservatively links later discards to prior decisions and stops at unsafe
boundaries. Added actual-to-shape and engine-to-actual matches. It remains
non-evaluative.

## Last complete validation before M45 edits

* Python: `484 passed, 3 skipped`.
* Golden QA: `3/3 passed`.
* Rust: `12 passed`.
* Web build, `cargo fmt --check`, and `git diff --check`: passed.

These results cover M39-M44. M45 was edited afterward and needs validation.

## M45 pause point — incomplete (historical)

This section records the historical pause point. M45 was resumed and completed
on 2026-07-15; see the completion note below.

Present now:

* `review/qa.py` builds a decision-point index per golden case;
* optional `expected/decision_points_snapshot.json` comparison exists;
* review normalization includes discard options, recommendation-shape matches,
  actual actions, and stable step fields;
* decision-point normalization was added and exported.

Still pending:

* expected decision-point snapshots for all fixtures;
* strengthened expected review snapshots (current subset expectations only
  enforce legacy counts);
* the required intentional mutation/failure test;
* post-M45 full validation.

Pause-time targeted health check (not a substitute for full validation):

* `python -m pytest tests/test_golden_qa.py -q`: `8 passed`;
* `python -m mahjong_agent.review.review_cli qa-golden --pretty`: `3/3`
  cases passed.

Observed fixture semantics during temporary inspection:

* `basic_draw_discard`: 14 options; actual `5p` is exact rank 1; mock engine
  recommends `1m` rank 5; engine-to-actual differs.
* `reach_and_dora`: no shape options/actions; shape states `not_available`; no
  temporal links.
* `red_five_equivalence`: 12 options; actual `5m` links to candidate `0m` as
  `kind` rank 1; mock engine recommends `1m`; engine-to-actual differs.

## Resume checklist

1. Review partial `review/qa.py` changes and its public export.
2. Strengthen all three expected review snapshots.
3. Add all three `decision_points_snapshot.json` files.
4. Add a mutation test proving a changed pipeline field fails.
5. Run targeted golden tests/CLI, then full Python, web, Rust, formatting, and
   diff checks. Only then mark M45 complete.

## Suggested later commits

1. Hygiene/docs plus M38 findings.
2. M39 screen recognizer.
3. M40-M41 Python/Rust rule analysis.
4. M42-M44 review, decision-point, and UI pipeline.
5. M45 only after completion and validation.

## Known product gaps

There is no authoritative platform decoder or production screen-to-event
reconstruction, production Mortal integration, scoring/yaku or defensive
danger model, or polished end-user UI/training workflow.

## Resumed progress — 2026-07-15

M46 shifted priority to the shortest safe in-client test path. The worktree now
supports passive capture-only calibration, confidence-gated 13/14-tile hand
analysis, compact watch output, exact 2586x1530 Riichi City closed-hand
geometry, and multiple position variants per tile. Both 13-tile and 14-tile
local replay screenshots passed end-to-end recognition and analysis. A live
non-table client frame was correctly blocked in all regions. Final validation:
Python `496 passed, 3 skipped`, web build passed, Rust `12 passed`, and
`git diff --check` passed. The client is launched; a user must manually enter a
replay/training table before the final live-table smoke can be performed. See
`docs/LIVE_SCREEN_SMOKE.md`.

The live replay-table smoke was subsequently completed on 2026-07-15. The
captured-image and live-window paths recognized the same 14-tile hand, passed
all gates, and returned identical 3-shanten/12-candidate analysis. After the
gate-transition change-detection fix, final Python regression was `497 passed,
3 skipped`; M46 is complete.

M47 then added two-frame successful-observation debouncing while keeping gate
failures immediate. A live replay-table smoke emitted at frame 1 with two
confirmed frames, and full Python regression passed with `500 passed, 3
skipped`; M47 is complete.

M48 made `__slotN` template variants slot-local while retaining canonical
cross-slot fallbacks. On the real 2586x1530 table screenshot, matching improved
from 102.58 to 47.70 ms/frame (9.75 to 20.96 fps) even as the library grew from
38 to 45 files. Recognition and analysis stayed identical; final regression
was `501 passed, 3 skipped`. M48 is complete.

M45 was then resumed and completed. All three curated fixtures now enforce
focused review and decision-point semantics for discard candidates,
recommendation matching, actual-action linkage, red-five equivalence, and
engine-to-actual comparison. Ordered list items use recursive subset matching
to tolerate additive fields without weakening length/order checks. An
intentional snapshot mutation fails as expected. Final validation: targeted
golden tests `10 passed`, golden CLI `3/3 passed`, Python `503 passed, 3
skipped`, web build passed, Rust `12 passed`, and `cargo fmt --check` passed.

M49 removes the analysis-side manual restart after a call by making
`--fixed-melds auto` the passive watcher default. Legal stable concealed counts
map uniquely to 0-4 fixed melds; transient counts remain explicitly unresolved,
and an explicit 0-4 override is retained. The existing real closed-hand table
screenshot still passes all 14 gates and returns the same 3-shanten/12-candidate
analysis. Open-hand screen geometry is not yet verified and may need a separate
configuration.
Final M49 validation: Python `516 passed, 3 skipped`, web build passed, Rust
`12 passed`, and `cargo fmt --check` passed.

M50 adds mutually exclusive `--human`/`--compact` presentation choices to the
passive watcher. Human mode emits one immediately flushed line containing gate,
hand, phase, melds, shanten, and bounded candidate/effective-tile information.
The known real-table screenshot produced the expected 3-shanten top-three line.
The current client was minimized, so no window capture was forced or activated.
Final M50 validation: Python `519 passed, 3 skipped`, web build passed, Rust
`12 passed`, and `cargo fmt --check` passed.

M51 adds exact `--region-indices` calibration. Confirmed local templates for
`5p` slot 3, `N` slot 11, and `4p` draw slot 13 raised the 15 historical replay
frames from `2/15` to `15/15` all-gate passes without lowering thresholds. The
local ignored library now has 49 files; a 100-frame real-screenshot benchmark
measured 46.35 ms/frame (21.57 fps).
Final M51 validation: targeted screen/template tests `58 passed`, Python `521
passed, 3 skipped`, web build passed, Rust `12 passed`, and `cargo fmt --check`
passed.

M52 adds `--image-dir`, optional recursion, and `--require-all-gates` to the
screen recognizer CLI. The two known replay directories pass `7/7` and `8/8`;
running both directory commands in parallel took about 2.5 seconds versus about
13 seconds for the earlier 15-process loop. Reports retain each hand and failed
slot list. Final M52 regression follows below.
Final M52 validation: Python `523 passed, 3 skipped`, web build passed, Rust
`12 passed`, and `cargo fmt --check` passed.

M53 closes capture-only, one-shot window, and every watch image in `finally`
paths. Optional watch `--failure-capture-dir` saves one uniquely named frame per
newly emitted gate failure and links it in all output modes. Targeted tests are
`61 passed`; the minimized client was not activated to manufacture a live test.
Final M53 validation: Python `524 passed, 3 skipped`, web build passed, Rust
`12 passed`, and `cargo fmt --check` passed.

M54 adds canonical `--template-audit` reporting and the consolidated
`docs/DEVELOPMENT_STATUS_2026-07-17.md`. The local 49-file library covers 18/37
tile faces (48.65%) plus `empty`; 15/15 historical fixture success must not be
treated as full-game template coverage. Final M54 regression follows below.
Final M54 validation: targeted screen/analysis tests `62 passed`, Python `525
passed, 3 skipped`, web build passed, Rust `12 passed`, and `cargo fmt --check`
passed.
