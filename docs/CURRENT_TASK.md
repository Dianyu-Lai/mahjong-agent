# Current Task: M60-5 Four-River Calibration / T3-0 Handoff

## Status

M60-5 Phase D static recognition baseline is implemented but awaits the full
post-change regression after resume. On the accepted 48-slot frame, one slot
is excluded as occluded and 47 are evaluated. Existing own-hand templates
reach 17/47 overall top-1 only because all 15 empty slots match; occupied-tile
top-1 is 2/32 (6.25%), or 2/21 (9.52%) where the expected label exists in the
portable template set. This proves a separate river-domain calibration set is
required; the own-hand template library must not unlock live public events.

M60-4 implementation and real-image correction are complete. M60-5 Phase C
now has real row-0 and row-1 geometry, six explicit slots per row for all four
rivers, manually transcribed truth, and two confirmed meld zones. It is static
calibration evidence, not live tile recognition or continuous event
reconstruction. T3-0 provides the generic source-manifest gate required
before a permitted
human/expert corpus can enter training. No human/expert corpus has been
acquired.
The corrected RTX 4060 CUDA pilot and weak-public-checkpoint comparison remain
the current training baseline; they prove the integration path, not game
strength.

## M60-5 Phase C — perspective slots and truth

A second real 2586x1530 Riichi City replay frame at East 1, turn 10 provides
all four complete first rows and second rows containing 2/3/2/2 discards for
bottom/right/top/left. All eight river crops normalize into upright local
views, and each row now declares six normalized slot rectangles.

The new `screen_table_layout_v1` and CLI:

* validate image size, region/slot bounds, seat, kind, river row, and rotation;
* losslessly rotate four seat orientations;
* freeze source/config/region/slot hashes in
  `screen_table_region_evidence_v1`;
* refuse accidental evidence overwrite.

Visual review rejected a naive equal-width split for the perspective side
rivers, then accepted explicit per-region slot bounds. The truth manifest has
48 slots: 32 readable tiles, 15 empty slots, and one explicitly occluded tile;
47 slots are recognition-evaluable. The accepted source hash is
`0fff148cc737b7d8fcb0da1ffdad0ff5722de1b6c69afcc3e9c16a19c453b33d`;
the slot-calibrated config hash is
`71e7f8e2b8930d8ad38c7cb6d9ded6ac5079af257ad7426cb60770b655801c52`;
the truth manifest hash is
`257074abb06341e584b1f4e4b5a548acc200bf8052d4983d247948ca52b2b2cd`.

No tile recognizer has been scored on these slots yet. River row 2, riichi
markers, and complete meld coverage remain uncalibrated. `public_events`
therefore remains false and screen-side defense stays unavailable.

## M60-4 — high-confidence label correction

The whole 44-image screen-capture inventory exposed a real failure:
`game_check_20260715.png` passed all fourteen confidence gates and reached
analysis, but visible slot 9 was `6s` while the recognizer returned `3s`.

Saved crop inspection showed an inherited template-label shift:

```text
actual: 6s 7s 8s 9s
stored: 3s 0s 6s 7s
```

No template image was deleted. Wrongly named files were moved to corrected
`legacy-corrected` variants, and canonical/slot templates were regenerated
from the original images.

M60-4 adds:

* provenance-tagged slot variants that do not overwrite older evidence;
* `observation_ready`, distinct from raw template confidence;
* `--require-all-ready` for directories expected to contain only hands;
* manifest acceptance requirements for all gates, exact truth, and ready
  analysis;
* CLI exit code 1 when declared calibration acceptance fails.

Current real evidence:

* corrected historical set: 7/7 frames and 98/98 slots;
* July regression frame: improved from 13/14 to 14/14;
* saved inventory: 35/44 raw-gate passes but only 18/44 usable observations;
* current library: 58 files and 18/37 correctly labeled canonical faces;
* point and defense context remains unavailable.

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

The first seven 2586x1530 Riichi City replay frames were relabeled from their
visible faces after M60-4 found the inherited souzu error. The corrected run
produced:

* 7/7 recognition gates passed;
* 7/7 exact labeled hands and 98/98 matching slots;
* 7/7 ready analyses and deterministic analysis replays;
* tile efficiency available in all seven;
* scoring and defense unavailable in all seven;
* round, scores, dora, and public-event coverage 0/7;
* `shape_only` confidence in all seven.

The report self-hash is
`3ad0235c5498eba4ba844ef81ea9621c35d6d43e00341e21f6209cb9584483cf`;
the recording SHA-256 is
`2ae0138d3b8678baf225b59a43531e025c41d6a455b80e1c87b695e331ae8616`.
Two complete regenerations were byte-identical.

This evidence is deliberately bounded: the corrected local template library
has 58 files but still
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

## T3-0 — permitted complete-game corpus intake

`mahjong_agent.training.source_manifest` now generates
`mahjong_game_source_manifest_v1` from locally supplied mjai JSONL files.
Every source declares:

* source identity and immutable revision;
* a selection description that exposes known population limits;
* rights status, documented basis, and intended use;
* relative file paths, SHA-256 values, event counts, and round counts.

The first schema deliberately requires one complete game per file: one leading
`start_game`, at least one `start_kyoku`, and one final `end_game`. The corpus
builder accepts this generic schema alongside the existing self-play schema
and independently rechecks:

* non-empty provenance, selection, and rights metadata;
* rights agreement with the corpus config;
* exact source-file membership and every file hash;
* complete-game boundaries plus file/total event and round counts;
* declared game count and source-manifest hash.

`permitted` and `redistributable` corpus sources can no longer omit
`source_manifest`. Synthetic fixtures and ordinary local-owned inputs retain
their existing optional-manifest behavior.

`configs/training-corpus-human.example.json` and
`docs/tasks/T3_0_permitted_game_source_manifest.md` document the handoff.
This is an intake contract, not evidence of permission, representativeness, or
model strength. No external data was downloaded or committed.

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

* focused Phase D table-layout/truth/recognition: 9 passed;
* Phase D full regression: pending after resume;
* Python: 640 passed, 3 skipped;
* focused M60-5 table-layout/truth: 8 passed;
* focused T3-0 source/corpus plus existing training contract: 27 passed;
* focused screen/calibration/recording: 76 passed;
* focused training/corpus/teacher audit: 20 passed;
* upstream public Akagi bot: 28 passed;
* Rust core: 12 passed;
* Web production build: passed (32 modules).
* Rust formatting: passed.

Generated datasets, checkpoints, wheels, and logs remain under ignored
`packages/py-core/artifacts/`.

## Next gates

1. Game-side: run a static recognition baseline on the 47 evaluable river
   slots, retaining crop-level failures and confidence gates.
2. Game-side: capture river row 2, a horizontal riichi tile, and populated
   top/left meld zones.
3. Game-side: expand the 18/37 own-hand coverage from visibly confirmed failed
   frames and label open-hand geometry.
4. Game-side: calibrate dora and round/score coverage before screen-side point
   advice; calibrate complete opponent public events, or use authoritative
   events, before screen-side defense advice.
5. Training-side T3: use the completed T3-0 intake gate to add a permitted
   representative human/expert corpus, then audit the declared selection
   before training.
6. Replace the public weak placeholder with a permitted strong Mortal/Akagi
   checkpoint and repeat the same frozen comparison.
7. Make no game-strength claim until representative data and match evaluation
   are available.
