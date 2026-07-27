# M50: Human-Readable Live Watch Output

**Status: complete (2026-07-15).**

## Problem

The passive watcher emitted formatted JSON. That is useful for machines and
debugging, but a changed hand could occupy many terminal lines and was hard to
read during an in-game smoke test.

## Goal

Provide a concise, immediately flushed terminal line for each emitted stable
observation without changing recognition, analysis, stabilization, or existing
JSON contracts.

## Implementation

* add mutually exclusive `--human` and `--compact` output modes;
* show frame, recognition gate, hand, phase, inferred melds, and shanten;
* show bounded discard candidates as `tile(shanten,ukeire)` during draw phase;
* show waits or ukeire with remaining own-hand counts during waiting phase;
* keep blocked/not-ready reasons explicit;
* flush JSON and human output after every observation.

## Example

```text
gate=passed hand=2m 5m 6m ... C C | phase=draw melds=0 shanten=3 | discard E(s3,u65), W(s3,u65), 2m(s3,u57)
```

## Safety boundary

Human output is a presentation layer over passive own-hand shape analysis. It
does not claim strategic quality, capture opponents, reconstruct events, click
the client, or enable autoplay.

## Validation

* screen/analysis targeted suite: `56 passed`;
* existing real-table screenshot: one-line output passed all recognition gates
  and preserved the known hand and analysis;
* full Python: `519 passed, 3 skipped`;
* web production build: passed;
* Rust: `12 passed`;
* `cargo fmt --check`: passed.
