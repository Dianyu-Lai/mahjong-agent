# Current Task: M60-1 / T2-1 Trusted Context and Audited Corpus

## Status

Implementation complete; project-wide regression and final audit are in
progress.

## M60-1 — trusted live analysis

Every analysis now carries a machine-readable `context_audit` for own-hand
tile efficiency, point lower bounds, and opponent defense evidence. Missing
table context is not treated as an empty table:

* point scenarios are withheld when round, score, dora, or meld history is
  unknown;
* defense evidence is withheld when opponent public events are incomplete;
* unavailable value/safety dimensions receive zero fusion weight;
* the API and UI expose `full`, `partial`, or `shape_only` confidence.

Passive recognition remains own-hand-only by default. An explicitly covered
`passive_table_observation_v1` JSON can be supplied through
`--observed-context`; it is validated and is never fabricated into an mjai
event stream.

## T2-1 — audited multi-game corpus

`mahjong_agent.training.corpus` now provides named multi-file sources,
rights/usage/provenance gates, input hashes, quality reports, deterministic
whole-game train/validation/test assignment, bounded JSONL shards, and a
manifest consumed directly by the trainer.

`mahjong_agent.training.benchmark` compares the deterministic shape rule,
external Mortal/teacher JSONL predictions, and a local checkpoint against the
same frozen examples.

## Pilot evidence

The isolated PyTorch CPU pilot produced 4 games / 4 examples, a frozen
2-train / 1-validation / 1-test split, 3 shards with zero game overlap, and
the full 64-channel / 8-block RTX 4060 baseline profile (232,677 parameters).
The isolated environment used CPU for the reproducibility check; CUDA AMP
remains the configured deployment path. Legal-action plumbing passed. This
synthetic pilot proves reproducibility and integration only; a strength claim
requires a legally usable representative real-game corpus.
