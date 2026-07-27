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

* recognize dora indicator, round/seat context, calls, and opponent discards;
* require stable observations and retain failure evidence;
* prefer an authoritative platform event source if one becomes available;
* do not fabricate continuous mjai events from ambiguous frames.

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

## Immediate sequence

1. keep M55-M59 and T1 regression gates green;
2. acquire a legally usable multi-game corpus and freeze T2 evaluation splits;
3. run the bounded manual passive table trial when the client is available;
4. implement M60 richer passive observation without fabricating mjai events;
5. extend yaku coverage and calibrate defensive risk only with suitable data.
