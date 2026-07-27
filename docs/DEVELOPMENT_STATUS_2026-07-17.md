# Development Status — 2026-07-17

## Executive assessment

The project has a tested deterministic riichi shape-analysis, replay/review,
engine-boundary, API/debug-UI, and passive screen-observation stack. It is ready
for a manual, read-only closed-hand table trial at the calibrated 2586x1530
Riichi City geometry. It is not yet a generally reliable full-game assistant.

The main near-term constraint is observation coverage, not shanten speed:

* 49 local template files;
* 18 of 37 canonical tile faces covered (`48.65%`), plus `empty`;
* 15/15 known historical closed-hand frames pass all gates;
* matcher benchmark: 46.35 ms/in-memory frame (21.57 fps);
* open-hand screen geometry has no direct evidence yet.

## Proven capabilities

* Python and experimental Rust shanten/waits/ukeire with fixed melds;
* draw-phase ranked discard-shape candidates;
* mjai state/replay/session/API/WebSocket and recording pipelines;
* external engine contracts, guardrails, local smoke tooling, and debug UI;
* replay review, diff, structured issues, decision points, and golden QA;
* fixed-region passive window capture with confidence and ambiguity gates;
* slot-aware templates, two-frame successful-observation stabilization, and
  automatic fixed-meld count inference from concealed tile count;
* one-line human watch output, batch screenshot QA, targeted calibration, and
  opt-in failed-frame evidence capture;
* no automated clicking or continuous conversion of screenshots into mjai
  events.

## Current verification baseline

M54 final validation is Python `525 passed, 3 skipped`, web production build
passed, Rust `12 passed`, and `cargo fmt --check` passed. Real screenshot
directories remain 7/7 and 8/8 all-gate passed.

## Missing template faces

```text
1m 3m 4m 0m 8m
2p 0p 6p 7p 8p 9p
2s 4s 5s 8s 9s
S P F
```

Do not synthesize or guess these templates. Collect them from visible, known
own-hand tiles using failed-frame capture and exact region-index calibration.

## Priority plan

### P0 — next manual table trial

1. User restores the client and manually enters replay/training or a permitted
   read-only test table.
2. Run the documented `--watch --analyze-hand --human` command with
   `--failure-capture-dir`.
3. Observe a bounded session (target: at least 20 minutes or one full replay).
4. Record gate pass/failure counts; calibrate only visually confirmed missing
   labels; re-run directory QA after each calibration group.
5. Capture at least one own open-hand state after chi/pon/kan.

Exit evidence: no resource growth/crash, stable one-line output, retained
failure frames, and an updated template audit.

### P1 — open-hand visual layout

Use the first verified open-hand frames to determine whether concealed slots
shift or resize. Only then add calibrated region sets or adaptive layout
selection. M49 already supports the analysis-side fixed-meld counts.

### P2 — richer table observation

Add dora and visible-tile/opponent-discard observation only after own-hand
coverage is reliable. This improves ukeire realism and enables a later danger
model, but should not be mixed into the current hand-template calibration.

### P3 — authoritative events and stronger decisions

Screen delta inference or a platform decoder is required before screenshots can
drive the live mjai session safely. Production Mortal integration, scoring/yaku,
defense, polished UI, and training workflows remain later product work.

## Repository state

`main` is 10 commits ahead of `origin/main`; the latest commit is M37
(`166dfde`). M38-M54 work remains uncommitted and unpushed. Local screenshots
and template images are intentionally ignored artifacts. No commit grouping or
remote publication should occur without an explicit user request.
