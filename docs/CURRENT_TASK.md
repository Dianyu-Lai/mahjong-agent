# Current Task: M60-2 / T2-2 Verified Observation and CUDA Pilot

## Status

Implementation, project-wide Python regression, and the corrected RTX 4060
CUDA pilot are complete. A real external Mortal comparison remains conditional
on a user-provided, locally runnable model/runtime; the export path itself is
implemented and covered by a persistent mjai bot regression.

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
It exports top-1 discard predictions plus a hashed runtime/corpus manifest.
Non-discard, missing, invalid, or illegal teacher responses reduce reported
coverage instead of being imputed.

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

The two previously documented local Akagi paths are absent on this machine,
and no local online settings/API key exists. The current upstream public bot
also requires an isolated Python 3.12 runtime for its precompiled libriichi
extension. Attempts to fetch the public placeholder-bot repository/ZIP made no
byte progress in the shell network and were terminated. Therefore no external
Mortal number is reported or imputed in this milestone.

Current regression:

* Python: 601 passed, 14 skipped;
* focused observation recording: 32 passed;
* focused training/corpus/teacher audit: 17 passed.

Generated datasets, checkpoints, wheels, and logs remain under ignored
`packages/py-core/artifacts/`.

## Remaining gates

1. Run the teacher exporter against a user-provided real Mortal/Akagi runtime;
   fixture results prove protocol behavior only.
2. Add real Mortal results to the existing rule/checkpoint comparison on the
   same 2,344-example frozen test split.
3. Perform a visually confirmed live screen calibration session and replay its
   recording; committed tests use deterministic payload fixtures.
