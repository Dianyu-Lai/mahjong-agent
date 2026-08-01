# Development Plan — 2026-07-27

## Outcome order

The shortest reliable path is:

1. deterministic tile efficiency;
2. explainable defensive evidence;
3. deterministic hand value and point calculation;
4. value/risk-aware decision fusion;
5. broader live observation;
6. supervised custom model training.

The order follows data dependencies. A model cannot repair missing round,
discard, call, dora, or winning-context observations.

## Current usable boundary

### Tile efficiency

Available now:

* shanten, waits, ukeire, and remaining effective tile counts;
* fixed melds;
* draw-phase ranked discard-shape candidates;
* passive own-hand recognition with confidence/stability gates;
* authoritative mjai replay/manual/live-event API paths.

The passive screen path is usable at the calibrated closed-hand geometry, but
template coverage is incomplete and shape order is not full strategic EV.

### Defense

M55 is available immediately when mjai events include opponent discards and
calls. It reports per-opponent genbutsu, simple/double suji, honor visibility,
and priority riichi/open threats. It does not claim calibrated deal-in
probability.

The own-hand-only screen path cannot produce this information yet.

### Scoring

Not implemented. A scoring recommendation requires winning context, hand
closure, meld composition, seat/round wind, riichi/tsumo/ron state, dora and
red dora, and a deterministic yaku/fu/point kernel.

## Milestones

### M56 — scoring payment kernel

Status: complete.

* deterministic han/fu-to-points calculation;
* dealer/non-dealer ron and tsumo payments;
* limit hands, honba, kyotaku, dora cycling, and red dora;
* no automatic yaku or fu inference.

### M57 — winning context and common-yaku kernel

Status: complete as `common_yaku_lower_bound_v0`.

* define a stable `WinningContext`;
* count dora/red dora separately from yaku;
* implement riichi, menzen tsumo, tanyao, yakuhai, chiitoitsu, and limit-hand
  point tables first;
* reject unsupported/ambiguous hands explicitly;
* test dealer/non-dealer ron and tsumo payments.

Exit: deterministic point results for a curated supported subset, never a
guessed score.

### M58 — wait-value estimates

Status: complete.

* evaluate supported yaku/points for each tenpai wait;
* expose ron and tsumo values separately;
* retain unsupported reasons per wait;
* do not combine remaining tile count with point value into one opaque score.

### M59 — efficiency/value/defense decision fusion

Status: complete.

* join discard-shape candidates, wait value, and M55 safety evidence;
* expose Pareto-style candidates: speed, value, and safety;
* keep weights configurable and show every contributing metric;
* compare the fused shortlist with Mortal output without declaring either
  source automatically correct.

### M60 — richer passive observation

Status: implementation complete through M60-4, with M60-5 Phase C static
slot calibration covering rows 0-1 of all four rivers. A seven-frame real-client
calibration and a separate high-confidence error frame bind every image,
template, config, report, and observation recording by hash and replay
deterministically. M60-4 corrected inherited souzu labels before accepting the
truth set.

* recognize dora indicator, round/seat context, calls, and opponent discards;
* require stable observations and retain failure evidence;
* prefer an authoritative platform event source if one becomes available;
* do not fabricate continuous mjai events from ambiguous frames.
* record hash-chained passive observations and deterministically replay the
  complete analysis result.
* keep confidence-gate success separate from labeled slot accuracy;
* rerun image recognition and observation analysis when verifying a versioned
  calibration report.
* distinguish raw template-gate success from a usable concealed-hand
  observation;
* fail calibration automation when declared truth/analysis requirements are
  not met;
* preserve slot-template provenance without overwriting older variants.
* calibrate four seat-specific discard rivers and normalize their rotations;
* extract six perspective-calibrated slots per river row and audit manual
  truth with explicit empty/occluded states;
* keep static region evidence separate from labeled tile recognition and
  continuous event inference.

### T1 — supervised custom model baseline

Training is a separate track rather than reusing historical milestone numbers.

Status: complete as `mahjong_discard_policy_v0`.

* freeze an observation/action schema compatible with the engine boundary;
* build a versioned mjai-to-example dataset generator;
* start with behavior cloning, not self-play;
* use a small 1D ResNet around 64 channels and 8 blocks;
* train with mixed precision and gradient accumulation on RTX 4060 8GB;
* emit `model.pth`, config, dataset manifest, metrics, and engine smoke fixture;
* compare legality, top-k action agreement, and replay regression before game
  strength claims.

Mortal or strong logs can later act as teachers after source rights, game-level
splits, and evaluation provenance are explicit. An 8B language model remains
an explanation layer, not the action policy.

### T2 - audited complete-game pilot and external teacher

Status: complete for the rule-generated integration corpus and public weak
placeholder reference.

* generate 64 complete Apache-2.0 RiichiEnv games with per-file hashes;
* freeze whole-game train/validation/test splits;
* train and evaluate the 64 x 8 policy on RTX 4060 CUDA;
* verify external bot source, license, revision, checkpoint, native module,
  tile dialect, prediction output, and corpus binding;
* compare the rule source, local checkpoint, and public Akagi weak placeholder
  on the same 2,344 frozen examples;
* keep strong-model and human-strength claims gated on permitted
  representative data.

### T3-0 - permitted corpus intake contract

Status: complete for the manifest generator and validation path; no
human/expert corpus has been acquired.

* generate `mahjong_game_source_manifest_v1` only from locally supplied files;
* require source revision, selection disclosure, rights basis, and intended
  use;
* require one complete mjai game per file;
* bind every file, event count, round count, and the source manifest by hash;
* re-audit boundaries and exact file membership before corpus generation;
* preserve the existing self-play source-manifest path;
* make no permission, representativeness, or strength claim from metadata
  alone.

## Immediate sequence

### Game-side

1. keep M55-M60 and T1-T2 regression gates green;
2. complete M60-5 river row 2, riichi orientation, top/left meld zones, and
   labeled discard slots;
3. expand the current 18/37 tile-face library only from visibly confirmed
   failed frames;
4. label an open-hand geometry set before enabling chi/pon/kan layouts;
5. add dora and round/score observation before screen-side point advice;
6. add all four players' discards/calls/riichi evidence before screen-side
   defense advice; prefer authoritative events if available.

The current screen priority remains tile efficiency first. Point and defense
logic already exists for complete mjai/observed context, but own-hand pixels
cannot supply its prerequisites.

### Training-side

1. use the T3-0 intake contract to acquire a permitted representative
   human/expert corpus with whole-game splits and source hashes;
2. audit selection coverage before training;
3. train the existing 64 x 8 baseline on that corpus and report legal/top-k
   metrics without claiming game strength;
4. repeat the frozen teacher comparison with a permitted strong Mortal model;
5. add calibrated game-strength evaluation only after representative data and
   opponents are available.
