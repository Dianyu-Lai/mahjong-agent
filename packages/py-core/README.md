# mahjong-agent core

Python core for tracking mjai events into deterministic table state.

## Run tests

From this directory:

```bash
python -m pytest
```

## Run the replay example

From this directory:

```bash
python -m mahjong_agent.replay.runner examples/simple_round.jsonl
```

## Supported mjai events

`TableState.update(event)` currently handles:

* `start_kyoku`
* `tsumo`
* `dahai`
* `chi`
* `pon`
* `daiminkan`
* `ankan`
* `kakan`
* `reach`
* `reach_accepted`
* `dora`

Other parsed mjai events are ignored for now and should not crash state updates.

## Current limitations

This package only tracks core state from mjai-style events. It does not implement
UI, Mortal integration, shanten, ukeire, yaku, full scoring, live capture, or
platform-specific adapters.
