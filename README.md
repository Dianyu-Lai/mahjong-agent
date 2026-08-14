# mahjong-agent

Local, deterministic Japanese riichi mahjong analysis tooling built around an
mjai event stream. The working application core is Python; React provides a
local debug workspace, and Mortal/Akagi-compatible engines remain isolated
behind subprocess boundaries.

## Current progress

The committed main line implements state reconstruction, shanten/waits/ukeire,
session orchestration, FastAPI/WebSocket debug transport, external engine
guardrails, recording/review/regression tooling, decision-point indexing, and
an ingress API for already-normalized live mjai events (M1-M37).

M38 completed Riichi City capture feasibility research. M39 hardened a passive
screenshot/template-recognition prototype for replay and local experiments.
M40 completed fixed-meld shanten, waits, and ukeire across the Python and
experimental Rust cores. M41 adds correct draw-phase discard shape candidates
instead of calculating invalid 15-tile pseudo-waits.
M42 carries bounded candidate summaries into recording review, regression
diffs, decision-point index v1, and the review workspace.
M43 cross-references engine discard recommendations with shape candidates,
including red-five equivalence, without assigning gameplay-quality labels.
M44 conservatively links those decision states to the subsequent actual
discard, enabling three-way engine/shape/actual replay inspection.
M45 makes that decision pipeline part of golden QA: curated fixtures now pin
discard candidates, red-five matching, actual-action linkage, and
engine/shape/actual relationships, including a mutation test that proves
semantic regressions fail the suite.
M46 adds the first passive in-client smoke loop: calibrated window capture,
confidence-gated hand recognition, and own-hand shanten/ukeire/discard-shape
output. It does not automate gameplay or reconstruct authoritative events.
M47 debounces successful live observations across consecutive frames while
keeping recognition failures immediate, reducing animation-frame flicker.
M48 limits position-specific templates to their matching slots while retaining
portable canonical fallbacks, more than doubling measured matcher throughput
as local coverage grows.
M49 lets passive analysis infer completed meld count from a stable concealed
hand, while refusing to guess during transient invalid tile counts. Open-hand
screen geometry still requires live calibration evidence.
M50 adds an immediately flushed `--human` watch mode that condenses each stable
observation into one terminal line while preserving the existing JSON modes.
M51 adds exact `--region-indices` template calibration. Four confirmed local
templates raised the 15-frame historical replay set from 2/15 to 15/15 gate
passes while retaining about 21.6 fps matcher throughput.
M52 adds one-process `--image-dir --require-all-gates` QA, reducing the known
15-frame audit from about 13 seconds to about 2.5 seconds while preserving
per-frame hand and failed-slot evidence.
M53 closes every captured Pillow image deterministically and adds opt-in
`--failure-capture-dir` evidence saving for newly emitted watch gate failures.
M54 reports canonical tile-face coverage: the then-current 49-file local
library covered 18/37 faces (48.65%) plus `empty`, so historical fixture
success is not
mistaken for complete live-game coverage.
M55 adds per-opponent defensive evidence to each draw-phase shape candidate in
the authoritative mjai path. Genbutsu and fully accounted fourth copies remain
distinct from weaker suji and honor-visibility heuristics; the result is not a
calibrated deal-in probability.
M56 adds the deterministic scoring payment kernel: resolved han/fu can now be
converted into dealer/non-dealer ron or tsumo payments, including limits,
honba, kyotaku, dora-indicator cycling, and red-dora counts. Automatic yaku/fu
inference remains the next boundary.
M57 adds explicit winning context, standard and chiitoitsu decomposition,
supported common yaku and fu, configurable rule variants, and structured
invalid/no-yaku outcomes. Results remain a labelled lower bound until broader
yaku coverage is complete.
M58 evaluates every tenpai wait under current and legal hypothetical-riichi
contexts. It exposes remaining copies plus separate ron/tsumo lower-bound
values through realtime/API views and the Web debug workspace, while retaining
unsupported outcomes and assumptions.
M59 adds explainable draw-phase decision advice across efficiency, supported
value, and per-opponent safety. Normal and threat profiles have configurable
weights; every raw metric and contribution remains visible, a separate Pareto
shortlist preserves tradeoffs, and engine agreement is reported without
declaring either source correct.
M60-2 records passive observations with frozen recognition/context settings
and deterministically re-analyzes them during replay. M60-3 adds labeled,
versioned real-image calibration: the first seven-frame client set reaches
7/7 exact hands and 98/98 matching slots after M60-4 corrected an inherited
souzu labeling error. M60-4 also adds provenance-tagged slot variants,
calibration acceptance failures, and a usable-observation gate distinct from
raw template confidence. The current 58-file library covers 18/37 correctly
labeled faces; scoring and defense remain unavailable without table context.
T1 adds a versioned supervised discard-policy baseline for RTX 4060: an mjai
dataset generator, 66-plane/37-action schema, small 1D ResNet training with
AMP and gradient accumulation, reproducible checkpoint/manifest/metrics
artifacts, inference CLI, and an optional local checkpoint engine.
T2 verifies the complete-game self-play, frozen split, CUDA training, and
external teacher comparison path. T3-0 adds a generic permitted-corpus intake
manifest with source revision, selection disclosure, rights basis, exact
file hashes, and independently rechecked one-game-per-file boundaries. No
human/expert corpus is bundled or claimed representative.
M60-5 Phase C adds hash-bound real geometry and six explicit slots per row for
rows 0-1 of all four discard rivers. It losslessly normalizes bottom, right,
top, and left orientations and audits manually transcribed truth while keeping
static slot evidence separate from recognition, riichi detection, and
continuous event inference.

See:

* `docs/PROJECT_CONTEXT.md` for product direction;
* `docs/ARCHITECTURE.md` for boundaries and data flow;
* `docs/CURRENT_TASK.md` for the active milestone;
* `docs/LIVE_SCREEN_SMOKE.md` for the first in-client passive smoke test;
* `docs/DEVELOPMENT_PLAN_2026-07-27.md` for efficiency, scoring, defense, and
  custom-model priorities;
* `docs/SCORING_RULES.md` for scoring coverage and rule-variant configuration;
* `docs/tasks/M59_efficiency_value_defense_fusion.md` for decision-fusion
  semantics and default priorities;
* `docs/TRAINING_BASELINE.md` for the T1 dataset, training, smoke, and local
  checkpoint-engine workflow;
* `packages/py-core/README.md` for backend commands;
* `apps/web-debug/README.md` for the debug UI.

## Validation

Set up the Python dev environment first (see
`packages/py-core/README.md`); then:

```text
cd packages/py-core && python -m pytest
cd apps/web-debug && npm install && npm run build
cd packages/rust-core && cargo test
```
