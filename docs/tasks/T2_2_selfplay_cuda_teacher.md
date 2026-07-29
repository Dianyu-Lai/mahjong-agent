# T2-2 Audited Self-play, CUDA Pilot, and Mortal Teacher Export

## Goal

Exercise the complete training pipeline on RTX 4060 hardware using
rights-audited complete games, while keeping model-strength claims separate
from pipeline evidence.

## Source decision

The default pilot corpus is locally generated with RiichiEnv 0.4.8, whose
package is Apache-2.0 licensed. This avoids silently treating public platform
logs as unrestricted training data. User-owned or explicitly permitted logs
can still be added as named corpus sources.

The `closed_shape_v1` generator accepts wins and riichi, chooses legal
discards with the deterministic project shape rule, and passes calls. It is a
rules-executed integration corpus, not a human-expert corpus.

## Generate and audit

```text
python -m mahjong_agent.training.selfplay \
  --output-dir artifacts/training/t2-selfplay/raw \
  --games 64 \
  --seed 20260729

python -m mahjong_agent.training.corpus \
  --config ../../configs/training-corpus-selfplay.example.json \
  --output-dir artifacts/training/t2-selfplay/corpus
```

The corpus configuration links `selfplay.manifest.json`. Corpus construction
fails if rights differ, files are missing or extra, hashes differ, paths are
unsafe, or the game count is inconsistent.

## Measured corpus

| Metric | Value |
|---|---:|
| Complete games | 64 |
| mjai events | 60,484 |
| Policy examples | 28,334 |
| Train games / examples | 55 / 24,778 |
| Validation games / examples | 3 / 1,212 |
| Test games / examples | 6 / 2,344 |
| Split overlap | 0 |
| Duplicates / skipped | 0 / 0 |

## CUDA profile

The isolated environment is verified with:

* NVIDIA GeForce RTX 4060 Laptop GPU, 8 GB class;
* PyTorch 2.11.0+cu128;
* CUDA available, compute capability 8.9;
* successful tensor forward and backward pass.

The first pilot uses 66 input planes, 64 channels, 8 residual blocks, batch
64, gradient accumulation 4, and CUDA AMP. The frozen test split is excluded
from optimization.

The corrected one-epoch run has 232,677 parameters and produced:

| Evaluation | Top-1 | Top-3 | Legal |
|---|---:|---:|---:|
| Validation | 76.07% | 93.98% | 100% |
| Frozen test | 76.15% | 94.75% | 100% |
| Source shape rule on frozen test | 100% | 100% | 100% |

An earlier pilot reported implausible 99% agreement. Investigation found that
the generator had treated the four-entry all-player meld array as four own
melds. A second audit fixed the legal mask after accepted riichi to allow only
the drawn tile. All corpus and model metrics above were regenerated after
these fixes.

## External teacher

Create a local config from `configs/mjai-teacher.local.example.json`, then:

```text
python -m mahjong_agent.training.teacher \
  --dataset artifacts/training/t2-selfplay/corpus/corpus.manifest.json \
  --config configs/mjai-teacher.local.json \
  --output artifacts/training/t2-selfplay/mortal-test.jsonl \
  --split test
```

The exporter keeps a persistent process per actor per source file and records
coverage failures explicitly. Runtime environment values are not copied into
the output manifest; only environment key names and configuration hashes are
recorded. Each actor-specific event stream masks all opponent starting hands
and opponent draws as `?`; the teacher never receives the full private
self-play state. Use `"{actor}"` in a command argument for bots such as Akagi
that take the player id positionally.

## Interpretation

Agreement with `closed_shape_v1` only shows that behavior cloning and
deployment work. It is not evidence of expert strength. A strength claim
requires a representative permitted corpus, a real external reference model,
and preferably game-level evaluation rather than discard agreement alone.
