# M48: Slot-Aware Template Matching

## Goal

Prevent live matching cost from growing as every position-specific tile
variant is compared against every hand slot.

## Design

* canonical `tile.png` templates remain portable across all slots;
* `tile__slotN.png` variants are evaluated only for slot `N`;
* variants of the same tile are collapsed before ambiguity scoring;
* `--slot-variants` calibration also writes one canonical base per distinct
  visible tile, preserving cross-slot coverage;
* unknown non-slot suffixes remain portable for backward compatibility.

## Measured result

On the existing 2586x1530 live-table screenshot and local template library:

```text
before: 38 files, 102.58 ms/frame, 9.75 fps
after:  45 files,  47.70 ms/frame, 20.96 fps
```

Despite seven additional template files, the hot path is approximately 2.15x
faster. The recognized 14-tile hand and ranked analysis are unchanged.

## Validation

* slot filtering selects the current slot variant only;
* variants collapse to one candidate per tile;
* calibration writes canonical plus per-slot files;
* real screenshot recognition remains gate-passing and semantically identical;
* full regression must pass.

## Result

* Targeted screen/template suite: `40 passed`.
* Full Python regression: `501 passed, 3 skipped`.
* `git diff --check`: passed.
* Live-table screenshot semantics remained identical after optimization.

**Status: complete.**
