# M47: Live Observation Stability

## Goal

Prevent transient animation frames from producing short-lived successful hand
analysis while preserving immediate visibility of recognition failures.

## Behavior

* reliable changed observations require two identical consecutive frames by
  default;
* `--stable-frames` makes the threshold explicit and configurable;
* any recognition-gate failure emits immediately;
* recovery from a failed frame must become stable again;
* `--emit-every-frame` remains an explicit diagnostic bypass;
* the final bounded watch frame does not sleep unnecessarily.

## Safety invariant

Debouncing may delay a successful recommendation but must never delay a newly
failed recognition gate.

## Validation

```text
python -m pytest tests/test_screen_hand_analysis.py tests/test_screen_recognizer.py
python -m pytest
```

## Result

* Unit sequence proves reliable output requires the configured consecutive
  frames.
* Failed gates emit on their first frame and recovery is debounced again.
* A real live replay-table smoke emitted only at frame 1 after two identical
  observations, reporting `observed_frames: 2` and the same analysis as M46.
* Full Python regression: `500 passed, 3 skipped`.
* `git diff --check`: passed.

**Status: complete.**

## Result

* Unit sequence proves reliable output requires the configured consecutive
  frames.
* Failed gates emit on their first frame and recovery is debounced again.
* A real live replay-table smoke emitted only at frame 1 after two identical
  observations, reporting `observed_frames: 2` and the same analysis as M46.
* Full Python regression: `500 passed, 3 skipped`.
* `git diff --check`: passed.

**Status: complete.**
