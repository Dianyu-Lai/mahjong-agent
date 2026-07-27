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
  --device cuda
```

Teacher lines contain `example_id` and `actions` (indices or mjai tile
strings). Missing predictions reduce reported coverage instead of being
silently imputed.
