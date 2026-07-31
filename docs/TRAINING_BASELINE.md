# T1 Supervised Policy Training Baseline

## Scope

T1 is an executable behavior-cloning baseline for physical discard decisions.
It is deliberately smaller than Mortal and is sized for an RTX 4060 8 GB:

* input: versioned `66 x 34` deterministic feature planes;
* action space: 37 physical discards, with red fives separate;
* model: 1D ResNet, 64 channels and 8 residual blocks by default;
* loss: legal-action-masked cross entropy;
* runtime: CUDA AMP plus gradient accumulation by default;
* artifacts: `model.pth`, `config.json`, `dataset_manifest.json`, and
  `metrics.json`;
* evaluation: validation loss, top-1, top-3, and legal-action rate;
* deployment: `TrainedPolicyEngine` through the existing engine boundary.

This baseline does not learn chi, pon, kan, riichi, ron, or tsumo decisions.
It does not claim Mortal-level strength. Input logs remain subject to their
source terms, privacy requirements, and redistribution restrictions.

## Environment

PyTorch is optional so the deterministic core remains lightweight. Create a
separate training environment and use the official PyTorch selector for the
Windows/CUDA install command that matches the installed driver:

* https://docs.pytorch.org/get-started/locally/

Then install this project:

```text
cd packages/py-core
python -m pip install -e ".[training]"
```

Confirm that `torch.cuda.is_available()` is true before using `--device cuda`.
The current project-wide Python 3.13 environment does not have PyTorch
installed; this is an environment fact, not a model-code fallback.

## Dataset contract

The generator accepts one or more mjai JSONL files. Each non-empty line must
be an mjai event object or an object containing an `event` object. A training
example is emitted immediately before a known draw-phase `dahai`.

```text
python -m mahjong_agent.training.dataset \
  examples/training_smoke.mjai.jsonl \
  --output artifacts/training/t1-smoke/examples.jsonl
```

The generator:

* resolves the physical red/non-red tile actually present in the hand;
* records legal physical discard actions;
* stores actor-relative public state and known concealed hand state;
* assigns stable content-derived game IDs for leakage-safe corpus splitting;
* rejects accidental output overwrite unless `--overwrite` is explicit;
* writes input/output SHA-256 values and the complete schema to a manifest;
* reports skipped reasons instead of inventing unknown hands.

The committed smoke log is synthetic and only verifies plumbing. It is not
training data for a strength claim. Its four synthetic game IDs exercise the
same whole-game validation split used for real corpora. A one-game ad hoc
dataset uses an explicitly reported deterministic example-level fallback.

## CPU smoke

After installing PyTorch:

```text
python -m mahjong_agent.training.train \
  --dataset artifacts/training/t1-smoke/examples.jsonl \
  --output-dir artifacts/training/t1-smoke/run \
  --channels 8 \
  --blocks 1 \
  --epochs 1 \
  --batch-size 2 \
  --gradient-accumulation-steps 1 \
  --device cpu

python -m mahjong_agent.training.predict \
  --checkpoint artifacts/training/t1-smoke/run/model.pth \
  --example artifacts/training/t1-smoke/examples.jsonl \
  --line 1 \
  --device cpu
```

## RTX 4060 starting profile

Start with the defaults rather than increasing the network:

```text
python -m mahjong_agent.training.train \
  --dataset artifacts/training/t1/examples.jsonl \
  --dataset-manifest artifacts/training/t1/examples.jsonl.manifest.json \
  --output-dir artifacts/training/t1/run-001 \
  --channels 64 \
  --blocks 8 \
  --epochs 5 \
  --batch-size 64 \
  --gradient-accumulation-steps 4 \
  --device cuda
```

AMP is enabled automatically on CUDA. If memory is tight, reduce batch size
before reducing feature coverage or silently changing the action schema.
Use `--no-amp` only for diagnosis.

PyTorch documents `torch.autocast` with `torch.amp.GradScaler` for mixed
precision, and recommends saving model `state_dict` data for flexible reload:

* https://docs.pytorch.org/docs/stable/notes/amp_examples.html
* https://docs.pytorch.org/tutorials/beginner/saving_loading_models.html

## Local engine

The generated checkpoint can be selected with:

```json
{
  "kind": "trained-policy",
  "checkpoint": "E:/mahjong-agent/artifacts/training/t1/run-001/model.pth",
  "device": "cuda",
  "top_k": 8
}
```

See `configs/trained-policy.local.example.json`. Loading uses the checkpoint
format and policy-schema guards plus strict `state_dict` matching.

## Next data-quality gates

Before strength comparisons:

1. record the source and license of every log corpus;
2. verify every source preserves game boundaries so the built-in group split
   never falls back to example-level splitting;
3. report skipped/invalid examples by source;
4. add call and riichi action labels only under a new schema version;
5. compare legal-action rate and top-k agreement on frozen replay fixtures;
6. run actual self-play only after supervised evaluation is stable.

## T3-0 permitted human/expert corpus intake

Do not point the corpus builder directly at third-party logs. First create a
generic, rights-audited source manifest from locally supplied complete mjai
games:

```text
python -m mahjong_agent.training.source_manifest \
  packages/py-core/artifacts/training/t3-human/raw \
  --output packages/py-core/artifacts/training/t3-human/raw/source.manifest.json \
  --source "replace-with-source-name" \
  --revision "replace-with-immutable-snapshot" \
  --selection "replace-with-population, tier, rules, dates, and exclusions" \
  --rights permitted \
  --rights-basis "replace-with-documented-permission-basis" \
  --intended-use research_training_and_evaluation
```

`mahjong_game_source_manifest_v1` requires one complete game per file:
`start_game` must be first, exactly one game may appear, at least one
`start_kyoku` must appear, and a single `end_game` must be last. It records
relative paths, SHA-256 values, event counts, round counts, source revision,
selection limitations, and the declared rights basis.
Corpus sources declared `permitted` or `redistributable` are rejected if they
do not bind a source manifest.

Then copy and edit `configs/training-corpus-human.example.json` and build the
frozen whole-game corpus normally. The builder replays the boundary audit and
checks exact file membership, hashes, rights, counts, and provenance before it
writes any policy examples.

This repository does not include a human/expert corpus. The manifest records a
permission claim but cannot establish legal permission or population
representativeness by itself. See
`docs/tasks/T3_0_permitted_game_source_manifest.md`.

## T2 audited corpus and frozen evaluation

Build named, audited sources into deterministic whole-game shards:

```text
python -m mahjong_agent.training.corpus \
  --config configs/my-corpus.json \
  --output-dir artifacts/training/t2/corpus
```

Sources declare an id, rights status, intended usage, provenance, and
paths/directories/globs. Accepted rights values are `owned`, `permitted`,
`redistributable`, and `synthetic`; unknown rights are rejected by default.
The manifest records hashes, quality counts, a seeded frozen split, and every
shard.

Train directly from the corpus manifest:

```text
python -m mahjong_agent.training.train \
  --dataset artifacts/training/t2/corpus/corpus.manifest.json \
  --output-dir artifacts/training/t2/run-001 \
  --device cuda
```

The test shards are excluded from optimization. Compare rule shape, a local
checkpoint, and optional external Mortal predictions on that frozen split:

```text
python -m mahjong_agent.training.benchmark \
  --dataset artifacts/training/t2/corpus/corpus.manifest.json \
  --split test \
  --checkpoint artifacts/training/t2/run-001/model.pth \
  --teacher mortal=artifacts/training/t2/mortal-predictions.jsonl \
  --device cuda \
  --output artifacts/training/t2/benchmark.json
```

Teacher lines contain `example_id` and `actions` (indices or mjai tile
strings). Missing predictions reduce reported coverage instead of being
silently imputed. When the adjacent teacher manifest exists, benchmarking
verifies its prediction hash, corpus hash, split, counts, and coverage before
using any record. It also hashes the local checkpoint and writes a versioned,
atomically replaced report when `--output` is supplied.

## T2-2 local complete-game pilot

For a source that can be regenerated locally without importing third-party
platform logs, install RiichiEnv and generate complete games:

```text
python -m mahjong_agent.training.selfplay \
  --output-dir artifacts/training/t2-selfplay/raw \
  --games 64 \
  --seed 20260729

python -m mahjong_agent.training.corpus \
  --config ../../configs/training-corpus-selfplay.example.json \
  --output-dir artifacts/training/t2-selfplay/corpus
```

`training-corpus-selfplay.example.json` requires the generator manifest.
Source rights, exact game-file membership, per-file hashes, and game count
must all match before examples are written.

The corrected seed-20260729 corpus has 64 complete games, 28,334 policy
examples, and a frozen 55/3/6 game split with no overlap. Because the
generator uses a deterministic shape policy, this is an engineering and
hardware pilot rather than a human-strength dataset.

Train the real 64 x 8 profile on the RTX 4060:

```text
python -m mahjong_agent.training.train \
  --dataset artifacts/training/t2-selfplay/corpus/corpus.manifest.json \
  --output-dir artifacts/training/t2-selfplay/run-64x8-cuda-pilot \
  --channels 64 \
  --blocks 8 \
  --epochs 1 \
  --batch-size 64 \
  --gradient-accumulation-steps 4 \
  --seed 20260729 \
  --device cuda
```

The corpus loader uses only frozen `train` and `validation` records; `test`
records stay out of optimization.

The one-epoch 232,677-parameter pilot reached 76.07% validation top-1 and
93.98% validation top-3. On 2,344 frozen test examples it reached 76.15%
top-1 and 94.75% top-3 with 100% legal predictions; the deterministic source
rule reached 100%. These are behavior-cloning plumbing metrics, not game
strength.

## Persistent mjai/Mortal teacher export

Copy `configs/mjai-teacher.local.example.json` to an ignored local config and
set the bot command. Also declare source, revision, license, intended usage,
and the entrypoint/checkpoint/native-library artifacts that must be hashed:

```text
python -m mahjong_agent.training.teacher \
  --dataset artifacts/training/t2-selfplay/corpus/corpus.manifest.json \
  --config configs/mjai-teacher.local.json \
  --output artifacts/training/t2-selfplay/mortal-test.jsonl \
  --split test
```

Use `"{actor}"` as the player-id command argument when the bot expects a
positional seat. The exporter expands it separately for seats 0 through 3.
Use `tile_dialect: "suffix_r_red_fives"` for the current public
Akagi-MjaiBot-Mortal build, whose libriichi accepts `5mr/5pr/5sr`; the default
`mjai_zero_red` sends `0m/0p/0s`. This conversion is restricted to tile-bearing
fields and is recorded in the teacher manifest.

The exporter starts one persistent bot per needed actor and source file,
replays authoritative source events, and captures the response immediately
before each frozen source discard. Compatible Akagi `meta.show` output adds up
to three ranked discard candidates; non-discard rows are ignored. A
non-discard primary choice, missing tile, invalid tile, or illegal discard is
reported as reduced coverage, never replaced by a rule prediction. Opponent
starting hands and draws are masked as `?` in each actor-specific stream
before events reach the teacher.

The public upstream 4P package was exercised in an isolated Python 3.12.13
environment with PyTorch 2.8.0+cpu and its packaged Windows libriichi module.
Its upstream-described weak placeholder checkpoint produced the following
agreement on the same frozen 2,344-example rule-generated test split:

| Policy | Coverage | Top-1 | Top-3 | Legal |
|---|---:|---:|---:|---:|
| Source shape rule | 100% | 100% | 100% | 100% |
| Local 64 x 8 checkpoint | 100% | 76.15% | 94.75% | 100% |
| Akagi public weak placeholder | 99.96% | 56.04% | 82.24% | 100% |

The one missing placeholder prediction was a non-discard choice. These figures
measure agreement with `closed_shape_v1`; they do not show that the local
checkpoint is stronger than Mortal. The ignored versioned report is
`artifacts/training/t2-selfplay/benchmark-three-way.json`.
