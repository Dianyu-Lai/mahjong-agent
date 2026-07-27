# Scoring Rules and Configuration

The scoring code separates three concerns:

1. `rules/scoring.py` converts resolved han/fu into payments.
2. `rules/hand_value.py` provides a conservative common-yaku lower bound.
3. `rules/wait_value.py` evaluates that lower bound separately for every wait.
4. platform or game configuration must select optional rule variants.

## Current defaults

* open tanyao: enabled;
* kiriage mangan: disabled;
* double-wind pair: 4 fu;
* counted 13+ han: yakuman-value;
* red dora: counted when red tiles are present.

These defaults are intended for the project's current online-client research
boundary. They are not asserted to match every tournament or platform.

## Configurable differences

`WinningContext` exposes:

* `open_tanyao`;
* `kiriage_mangan`;
* `double_wind_pair_fu`.

`calculate_points` also exposes `kazoe_yakuman`.

For example, WRC 2025 enables open tanyao and kiriage mangan, assigns 2 fu to
a double-wind pair, and does not use red fives. Its 13+ han non-yakuman limit
has yakuman-equivalent value. See:

* https://www.worldriichi.org/wrc-rules
* https://static1.squarespace.com/static/634a7884c297a25f06589b79/t/6834d67360e19c1da6c0d12c/1748293243651/WRC%2BRules%2B2025.pdf

The exact Riichi City room rules must be confirmed from the selected room or
platform documentation before automatic values are presented as exact.

## Accuracy label

M57 results use `common_yaku_lower_bound_v0`. They can undercount a hand whose
yaku are outside the supported set. They never use dora alone to establish a
winning hand, and they reject incomplete hands or a winning tile absent from
the concealed winning hand.

M58 preserves the same label for each ron and tsumo wait result. A closed
non-riichi hand also receives a separate `riichi_hypothetical` scenario; an
open hand does not. Suited-five waits assume a non-red winning five and expose
that assumption explicitly. Remaining copies and point values are not
multiplied into an implied expected value.
