# M46: Passive Live Hand Assistant

## Goal

Reach the shortest safe path to an in-game smoke test: capture a calibrated
game window, recognize the local concealed hand, and print useful local rule
analysis without clicking the client or fabricating a continuous mjai stream.

## Scope

* opt-in `--analyze-hand` support in the screen recognizer CLI;
* 13-tile shanten/waits/ukeire output;
* 14-tile ranked discard-shape output;
* fixed-meld concealed-hand counts;
* refuse analysis when recognition confidence is below the configured gate;
* clearly label results as `own_hand_only` visibility.

## Safety boundary

This milestone is passive observation only. It does not automate clicks, infer
calls or opponent actions, reconstruct authoritative mjai events, evaluate
defense/yaku/value, or post watch frames to the live event endpoint.

## In-game smoke command

```text
python -m mahjong_agent.sources.screen_recognizer_cli \
  --config examples/screen_recognizer_config.riichi-city-2586x1530.json \
  --window-title "麻雀一番街" --watch --analyze-hand --compact
```

The local config and tile templates must first be calibrated for the exact
window size, scale, theme, and tile skin.

The included 2586x1530 regions were recovered exactly from the existing replay
capture/crop artifacts and match the currently installed client's captured
geometry. Populate its ignored template directory from known visible hands;
use `empty` for the separated draw slot while it is unoccupied:

```text
python -m mahjong_agent.sources.screen_template_cli \
  --config examples/screen_recognizer_config.riichi-city-2586x1530.json \
  --window-title "麻雀一番街" \
  --labels 1m,2m,3m,4m,5m,6m,7m,8m,9m,E,S,W,N,empty \
  --slot-variants --overwrite
```

The labels above are syntax examples only: enter the actual visible tiles from
left to right. Repeat with different known hands until the required tile skins
are represented.

## Implemented result

* Added opt-in recognized-hand analysis and compact watch output.
* Added capture-only calibration output without requiring a config.
* Recovered exact 2586x1530 closed-hand coordinates from local artifacts.
* Added position/background variants using `label__slotN.png` filenames.
* Added absolute confidence and best-vs-second-best margin gates.
* Verified 13-tile waiting analysis and 14-tile ranked discard analysis from
  real local Riichi City replay screenshots.
* Verified a live non-table client frame fails all recognition gates.
* Verified a real live replay-table frame passes all 14 gates and produces the
  same hand/analysis as its captured screenshot.
* Watch change detection includes recognition-gate transitions, so an
  unchanged best-label guess cannot hide a new ambiguity failure.

## Validation

```text
Python: 497 passed, 3 skipped
Web debug production build: passed
Rust: 12 passed
git diff --check: passed
```

The manual replay-table acceptance step passed its original confidence gate on
2026-07-15. M60-4 later proved that slot 9 was visibly `6s`, not `3s`; the
original template label and resulting analysis were therefore wrong despite
all fourteen gates passing. The corrected hand is
`2m 5m 6m 6m 7m 1p 3p 4p 5p 6s E W C C`.

This historical acceptance result is superseded by the labeled M60-4
calibration and is retained here to document why confidence alone is not a
truth gate.

**Status: complete.**
