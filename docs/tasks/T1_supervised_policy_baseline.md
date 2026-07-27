# T1: Supervised Discard-Policy Baseline

## Status

Complete.

## Goal

Deliver the first executable, reproducible custom-model loop that can be
trained on an RTX 4060 without changing the existing engine boundary.

## Delivered

* versioned `mahjong_discard_policy_v0` observation/action contract;
* 66 actor-relative feature planes over the 34 tile kinds;
* 37 physical discard actions, preserving red/non-red five identity;
* streaming mjai JSONL replay-to-example generator;
* content-derived example and game IDs;
* input/output SHA-256 manifest and structured skip reasons;
* whole-game train/validation splitting when multiple game IDs exist;
* legal-action-masked 1D ResNet policy;
* RTX 4060 defaults: 64 channels, 8 blocks, batch 64, accumulation 4, AMP;
* deterministic seed handling and optional Windows DataLoader workers;
* validation loss, top-1, top-3, and legal-action-rate metrics;
* strict `state_dict` checkpoint with schema and format guards;
* `model.pth`, `config.json`, `dataset_manifest.json`, and `metrics.json`;
* inference CLI and `trained-policy` local engine configuration;
* four-game synthetic smoke fixture and automated engine smoke.

## Verified smoke

The current project Python environment intentionally remains torch-free. An
ignored isolated environment under `artifacts/training` used official
PyTorch `2.13.0+cpu` to verify the optional path:

* dataset CLI: 4 examples, 4 whole-game groups, no skipped events;
* tiny model: 8 channels, 1 block, 22,341 parameters;
* training: 1 epoch, whole-game split, legal-action rate `1.0`;
* checkpoint load and top-k inference: passed;
* `TrainedPolicyEngine` legal-discard smoke: passed;
* Windows DataLoader `num_workers=1`: passed;
* isolated PyTorch suite: `7 passed`.

The tiny smoke metrics are plumbing evidence only. They are not a game-strength
result. CUDA/RTX throughput still needs to be measured in the user's dedicated
CUDA environment.

## Boundaries

T1 learns only physical discard imitation. It does not yet:

* label chi, pon, kan, riichi, ron, tsumo, or pass actions;
* provide a licensed or redistributable human/Mortal corpus;
* use self-play, offline RL, or value learning;
* produce calibrated game-strength, rank-EV, or deal-in claims;
* let an 8B language model choose actions.

## Validation

* non-PyTorch schema/dataset/config suite: `32 passed, 1 skipped`;
* isolated real-PyTorch T1 suite: `7 passed`;
* dataset, train, predict, engine, and worker smoke commands: passed;
* project-wide Python regression: `596 passed, 4 skipped`;
* Web production build: passed;
* Rust regression: `12 passed`;
* `git diff --check`: passed.

## Next product boundary

T2 should acquire or generate a legally usable multi-game corpus, freeze
game-level splits, report per-source data quality, and compare top-k agreement
plus replay behavior against deterministic and Mortal teachers before any
strength claim. M60 can proceed independently for richer passive observation.
