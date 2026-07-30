# Current Task: M60-3 Real Passive Calibration / T3 Preparation

## Status

M60-3 implementation and the first real-image calibration are complete.
The corrected RTX 4060 CUDA pilot and weak-public-checkpoint comparison remain
the current training baseline; they prove the integration path, not game
strength.

## M60-3 — labeled real-image calibration

`screen_calibration_manifest_v1` now freezes source metadata, recognizer
config, ordered real frames, per-slot truth labels, analysis options, stability
settings, and optional observed context.

`screen_calibration_report_v1` binds the manifest, config, template inventory,
screenshots, context, and observation recording by SHA-256. Verification:

* validates every evidence hash and the report self-hash;
* reloads the frozen recognizer and reruns every screenshot;
* compares all recognized slots and recognition-gate results;
* deterministically re-analyzes the bound observation recording.

The first seven visually transcribed 2586x1530 Riichi City replay frames
produced:

* 7/7 recognition gates passed;
* 7/7 exact labeled hands and 98/98 matching slots;
* 7/7 ready analyses and deterministic analysis replays;
* tile efficiency available in all seven;
* scoring and defense unavailable in all seven;
* round, scores, dora, and public-event coverage 0/7;
* `shape_only` confidence in all seven.

The report self-hash is
`f9fa7001a7b4eac0801cd667e34249d248f8354928fec9d9cdc068d6be5cb63a`;
the recording SHA-256 is
`2eda095e36784a2cbe9becedbf69972659a3211b6f4506d5fe13b2b6833f1042`.
Two complete regenerations were byte-identical.

This evidence is deliberately bounded: the local template library still
covers only 18/37 canonical faces, and there is no calibrated screen coverage
for open hands, dora, round/scores, or all players' public events.

## M60-2 — replayable passive observation

Passive screen output can now be written as
`passive_observation_recording_v1` JSONL with:

* a hashed header that freezes recognition thresholds, regions, actor,
  analysis options, and the exact observed-context overlay;
* contiguous observation sequence numbers and a SHA-256 for every full
  payload;
* deterministic replay that reruns hand analysis and compares the complete
  result rather than trusting the recorded recommendation;
* explicit recognition-gate counts and `shape_only`, `partial`, or `full`
  context-confidence counts;
* rejection of non-boolean or unknown observation coverage fields.

No screen observation is promoted into an authoritative mjai event stream.
When round, score, dora, or public-event coverage is absent, scoring and
defense remain unavailable exactly as in M60-1.

## T2-2 — rights-audited self-play and external teacher export

`mahjong_agent.training.selfplay` generates complete local mjai games through
RiichiEnv 0.4.8. The source manifest records the Apache-2.0 simulator,
generation policy, seed, per-game event counts, and per-file hashes.

The corpus builder can require that source manifest and verifies:

* schema and declared rights agreement;
* the exact file set;
* every game SHA-256;
* declared game count;
* the source-manifest hash copied into the corpus audit.

The deterministic seed `20260729` pilot generated:

* 64 complete games and 60,484 mjai events;
* 28,334 discard-policy examples;
* 55 / 3 / 6 games in train / validation / test;
* 24,778 / 1,212 / 2,344 examples in those splits;
* zero duplicate files, skipped examples, or split overlap.

`mahjong_agent.training.teacher` replays only the source games required by a
frozen split and keeps one persistent mjai/Mortal process per actor per source
file.
It exports up to three ranked discard predictions plus a hashed runtime/corpus
manifest.
Non-discard, missing, invalid, or illegal teacher responses reduce reported
coverage instead of being imputed.

The external runtime config can now declare:

* source, revision, license, and intended usage;
* SHA-256 checks for the entrypoint, checkpoint, model definition, native
  libriichi module, and license;
* the red-five tile dialect (`mjai_zero_red` or
  `suffix_r_red_fives`).

Teacher export verifies declared runtime artifacts before spawning the bot,
records the resolved hashes in its manifest, and extracts up to three ranked
discard actions from compatible `meta.show` output. Benchmarking verifies the
teacher output hash, corpus hash, split, target count, record count, and
coverage before reporting metrics.

## Environment and verification

The isolated `t2-cuda-venv` uses PyTorch 2.11.0+cu128. A real CUDA
forward/backward check passed on the NVIDIA GeForce RTX 4060 Laptop GPU.

The corrected one-epoch 64-channel / 8-block AMP pilot has 232,677 parameters.
It reached 76.07% validation top-1 and 93.98% validation top-3 agreement. On
the frozen test set it reached 76.15% top-1 and 94.75% top-3, with 100% legal
predictions. The deterministic source rule reaches 100% on that test set.

The first pilot exposed and led to fixes for two data-quality defects:

* the generator initially counted the four-player meld array as four own
  melds instead of selecting the acting player's meld list;
* post-riichi examples initially exposed all hand discards instead of only
  the drawn tile.

The corpus was regenerated and the checkpoint retrained after both fixes.

The upstream public Akagi 4P package was recovered from its official GitHub
repository into an ignored local runtime. It passed its 28 upstream tests
under isolated Python 3.12.13, PyTorch 2.8.0+cpu, and the packaged Windows
libriichi extension. Its checkpoint is the upstream-documented weak 5.12 MB
placeholder and is used only as an external protocol/evaluation reference.

On the same 2,344 frozen examples:

| Policy | Coverage | Top-1 | Top-3 | Legal |
|---|---:|---:|---:|---:|
| Source shape rule | 100% | 100% | 100% | 100% |
| Local 64 x 8 checkpoint | 100% | 76.15% | 94.75% | 100% |
| Akagi public weak placeholder | 99.96% | 56.04% | 82.24% | 100% |

The single uncovered placeholder example was a non-discard choice. The
three-way report is
`artifacts/training/t2-selfplay/benchmark-three-way.json` with SHA-256
`1afa27db02ac6c4986260dbae735eb42cd3f0d1128dcf4a4ed6cb31498baccf7`.
These are agreement metrics against `closed_shape_v1`, not game-strength
rankings.

Current regression:

* Python: 621 passed, 3 skipped;
* focused screen/calibration/recording: 72 passed;
* focused training/corpus/teacher audit: 20 passed;
* upstream public Akagi bot: 28 passed;
* Rust core: 12 passed;
* Web production build: passed (32 modules).
* Rust formatting: passed.

Generated datasets, checkpoints, wheels, and logs remain under ignored
`packages/py-core/artifacts/`.

## Next gates

1. Game-side: expand the 18/37 own-hand template coverage from visibly
   confirmed failed frames, then label an open-hand geometry set.
2. Game-side: calibrate dora and round/score coverage before screen-side point
   advice; calibrate complete opponent public events, or use authoritative
   events, before screen-side defense advice.
3. Training-side T3: add a permitted representative human/expert corpus with
   source hashes and whole-game splits.
4. Replace the public weak placeholder with a permitted strong Mortal/Akagi
   checkpoint and repeat the same frozen comparison.
5. Make no game-strength claim until representative data and match evaluation
   are available.
