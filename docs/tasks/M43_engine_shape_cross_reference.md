# M43: Engine Recommendation Shape Cross-Reference

## Background

M42 decision points contain both an engine recommendation and bounded M41
discard shape candidates. Consumers currently have to join these fields and
handle red-five equivalence themselves.

## Goal

Add a stable observability field describing whether and where an engine's
discard recommendation appears in the shape candidates. This is a protocol and
debugging cross-reference, not a gameplay-quality judgment.

## Status values

```text
exact          normalized exact tile label matched
kind           same 34-kind matched, such as 5m versus 0m
unmatched      discard recommendation had no candidate match
not_available  recommendation exists but no shape candidates are available
not_applicable recommendation is not a discard action
```

No match object is emitted when there is no recommendation.

## Required work

1. Add a pure helper for recommendation/candidate matching.
2. Normalize mjai red-five labels before exact comparison.
3. Fall back to 34-kind comparison when exact physical label differs.
4. Preserve matched rank, tile, resulting shanten, effective count, wait count,
   and ukeire-kind count.
5. Add per-step and recording-level review fields.
6. Expose the mapping in decision-point indexes and summary counts.
7. Compare recording-level mapping changes as warnings.
8. Display match status and rank in web-debug.
9. Cover all statuses and old reports.

## Non-goals

* recommendation grading or mistake detection;
* score/yaku/defense analysis;
* changing engine decisions;
* training labels or production UI.

## Validation

```text
python -m pytest
python -m mahjong_agent.review.review_cli qa-golden --pretty
npm run build
cargo test
```

## Implementation results

The shared matcher normalizes mjai tile labels, prioritizes exact physical tile
matches, and falls back to 34-kind equivalence. Review matching uses the full
valid candidate list before M42 truncation, so a recommendation can retain a
rank greater than eight. Decision points can also reconstruct the match for
pre-M43 reports that already contain M42 summaries.

Recording reports count all match statuses and preserve both the latest status
and latest evaluated exact/kind/unmatched status. Review diff treats summary
changes as warnings. Web-debug shows status, rank, matched tile, resulting
shanten, and effective count.

Final verification:

```text
Python: 475 passed, 3 skipped
Golden recording QA: 3/3 passed
Web: Vite production build passed
Rust: 12 tests passed
```
