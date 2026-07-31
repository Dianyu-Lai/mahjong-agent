# T3-0 Permitted Game Source Manifest

## Outcome

T3-0 adds the auditable intake gate needed before a human or expert corpus can
enter policy training. It does not download, bundle, or claim permission for
any third-party records.

`mahjong_agent.training.source_manifest` creates a
`mahjong_game_source_manifest_v1` from locally supplied mjai JSONL games. The
operator must record:

* source identity and immutable revision;
* how the games were selected, including known representativeness limits;
* rights status, rights basis, and intended use;
* one relative path, SHA-256, event count, and round count per game.

The generator accepts only `owned`, `permitted`, `redistributable`, or
`synthetic` rights declarations. A declaration is provenance, not legal
advice or automatic proof of permission.

## Whole-game boundary

The first generic manifest version deliberately requires one complete game per
file:

* first non-empty event: `start_game`;
* exactly one `start_game`;
* at least one `start_kyoku`;
* exactly one final `end_game`.

This keeps each content-derived game id intact when the corpus builder assigns
the frozen train, validation, or test split. Files containing multiple games
or partial games must be normalized before intake.

## Build and verify

From an environment with `packages/py-core` installed:

```text
python -m mahjong_agent.training.source_manifest \
  packages/py-core/artifacts/training/t3-human/raw \
  --output packages/py-core/artifacts/training/t3-human/raw/source.manifest.json \
  --source "replace-with-source-name" \
  --revision "replace-with-immutable-snapshot" \
  --selection "replace-with-population, rules, tier, time range, and exclusions" \
  --rights permitted \
  --rights-basis "replace-with-documented-permission-basis" \
  --intended-use research_training_and_evaluation

python -m mahjong_agent.training.corpus \
  --config configs/training-corpus-human.example.json \
  --output-dir packages/py-core/artifacts/training/t3-human/corpus
```

The corpus builder accepts the new generic schema alongside the existing
`mahjong_selfplay_corpus_v1`. For a generic source it rechecks:

* source metadata and non-empty selection disclosure;
* rights agreement between corpus config and source manifest;
* exact input-file membership;
* every file SHA-256;
* every complete-game boundary;
* per-file and total event counts;
* per-file round counts and declared game count.

Any corpus source declared `permitted` or `redistributable` must bind a source
manifest; the builder rejects an unbound source before writing examples.

The verified manifest hash, provenance, rights, format, and boundary summary
are copied into `corpus.manifest.json`.

## Tests

The T3-0 regression covers:

* successful permitted-source manifest and corpus construction;
* incomplete-game rejection;
* rights mismatch rejection;
* missing-manifest rejection for permitted sources;
* source-file tamper detection;
* missing selection disclosure rejection;
* independent event-count recomputation;
* compatibility with the existing self-play source manifest.

Verification on 2026-07-31:

* focused T3-0 plus existing training contract: 27 passed;
* full Python suite: 632 passed, 3 skipped;
* Rust formatting: passed;
* Rust core: 12 passed;
* Web production build: passed, 32 modules.

## Remaining gate

T3 has not acquired representative human/expert data. Before training, a user
must supply a permitted corpus and an honest selection description. Agreement
metrics on such a corpus still measure behavior cloning, not game strength.
