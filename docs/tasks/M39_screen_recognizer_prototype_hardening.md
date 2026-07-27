# M39: Screen Recognizer Prototype Hardening

## Background

M37 added an ingress API for already-normalized mjai events. M38 established
that the Riichi City Windows client can be observed through passive
`PrintWindow` screenshots in replay view and produced a fixed-region template
recognition prototype.

The prototype is useful research code, but its first implementation compares
every pixel in Python, cannot represent an empty draw slot, resolves template
paths relative to the process working directory, and can post repeated
`start_kyoku` events from watch mode. Those properties make it too slow and too
easy to misuse as an authoritative live source.

## Goal

Produce a fast, deterministic, explicitly bounded recognizer for screenshots
and passive replay observation. Keep all uncertain results observable, and do
not convert changing frames into mjai events without an event-state model.

## Required work

1. Replace the Python per-pixel squared-error loop with Pillow's native image
   difference/statistics path while preserving normalized MSE semantics.
2. Accept `empty.png` as a reserved template and omit matched empty slots from
   the recognized hand.
3. Validate rectangle dimensions, confidence range, actor/oya range, score
   count, and candidate count.
4. Resolve relative `template_dir` values against the JSON config directory.
5. Close template and screenshot files deterministically after loading.
6. Refuse low-confidence HTTP posts.
7. Refuse `--watch --post-live-url`; watch mode may emit observations only.
8. Ignore Python caches, Rust targets, and local capture artifacts at the root.
9. Add focused regression tests and document usage and safety boundaries.

## Acceptance criteria

* Existing recognition distance/confidence behavior remains deterministic.
* A template directory may contain normal mjai tile labels plus `empty.png`.
* Empty matches do not enter a generated hand.
* Config files work regardless of the current working directory.
* Invalid config values fail early with clear errors.
* Watch mode cannot mutate the live mjai endpoint.
* Low-confidence one-shot recognition cannot be posted.
* The synthetic 34-template/14-slot benchmark is materially faster than the
  initial approximately 207 ms/frame baseline.
* The full Python suite, frontend build, and Rust tests pass.

## Results

The template comparison hot path now uses `ImageChops.difference` and
`ImageStat.Stat` rather than Python pixel iteration. On the same synthetic
34-template, 14-slot, 52x72 benchmark, throughput improved from approximately
4.8 fps (206.9 ms/frame) to 41.3 fps (24.2 ms/frame), an approximately 8.5x
speedup.

The recognizer now supports `empty.png`, filters empty slots from hands,
resolves template paths relative to its config, validates config shape, closes
loaded files, and blocks unsafe watch/low-confidence posting.

## Remaining boundary

This is still screenshot classification, not event reconstruction. A future
task must define temporal state, confidence aggregation, calibration, and
draw/discard/call inference before any continuous screen source can target the
M37 live endpoint.
