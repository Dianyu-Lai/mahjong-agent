# Current Task: T1 Supervised Discard-Policy Baseline

Active task file: `docs/tasks/T1_supervised_policy_baseline.md`

## Status

T1 is complete.

## Goal

Freeze a versioned discard-policy schema and deliver a reproducible
mjai-to-dataset, small-ResNet training, checkpoint, inference, and engine smoke
loop sized for RTX 4060.

## Delivered

* 66-plane actor-relative observation and 37 physical discard actions;
* deterministic JSONL dataset generation with hashes and game IDs;
* whole-game validation split and structured skipped-example counts;
* 64-channel, 8-block 1D ResNet with AMP and gradient accumulation;
* checkpoint/config/manifest/metrics artifacts;
* inference CLI and optional local trained-policy engine.

## Validation

* non-PyTorch schema/dataset/config suite: `32 passed, 1 skipped`;
* isolated official PyTorch 2.13 CPU suite: `7 passed`;
* dataset/train/predict/engine/Windows-worker smoke: passed;
* project-wide Python regression: `596 passed, 4 skipped`;
* Web production build: passed;
* Rust regression: `12 passed`;
* `git diff --check`: passed.

## Next product boundary

T2 should establish a legally usable multi-game corpus and frozen evaluation
split. M60 can independently expand passive table observation.
