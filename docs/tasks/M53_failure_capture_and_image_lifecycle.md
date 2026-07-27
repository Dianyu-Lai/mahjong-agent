# M53: Failure Capture and Image Resource Lifecycle

**Status: complete (2026-07-17).**

## Problems

* Long-running watch frames and window/capture one-shots did not explicitly
  close their Pillow images after recognition.
* An unseen tile correctly failed the gate, but its exact frame could disappear
  before the user captured calibration evidence.

## Goal

Keep passive watch resource usage bounded and make real template-coverage
failures recoverable without clicking or pausing the game.

## Implementation

* close images in capture-only, one-shot window, and every watch iteration;
* close in `finally` blocks even when recognition or output fails;
* add watch-only `--failure-capture-dir`;
* save one uniquely named PNG for each newly emitted gate-failure observation;
* expose its absolute path in full, compact, and human output;
* reject the capture option outside watch mode;
* retain immediate failure emission and observation deduplication.

## Safety and storage boundary

Failure capture is opt-in and local. It does not activate the window, click the
game, infer a label, lower gates, post events, or save every repeated frame.
Frames can contain the visible client and remain ignored local artifacts.

## Validation

* targeted screen/analysis suite: `61 passed`;
* tests prove capture-only and watch images are closed;
* tests prove a failed watch frame is saved and linked from compact output;
* post-change real directory QA remains `7/7` plus `8/8` all-gate passed;
* no live window was forced open because the client is minimized;
* Python: `524 passed, 3 skipped`;
* web production build: passed;
* Rust: `12 passed`;
* `cargo fmt --check`: passed.
