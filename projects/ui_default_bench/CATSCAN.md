# CATSCAN: UI default bench

Parent: [Gamma research projects](../CATSCAN.md)

## Target

Decide, under a contract frozen before scoring, whether React buys enough on one matched interactive app to be the default over direct DOM.

## Authority

- Owns the contract, the shared kernel, the harness, the arms and their run records.
- Does not own the starters the arms are built from, or the Reploid case study.

## Scope

`projects/ui_default_bench/`.

## Contracts

- Input: the [contract](CONTRACT.md), its [machine-readable form](contract.json) and the [kernel](kernel/).
- Output: per-run raw measurements, the correctness-gate result per arm and browser, and one of refuted, supported or undecided.

## Invariants

- Every arm uses the kernel unmodified and shows every token the feed delivers.
- Primary outcomes and thresholds are fixed before a scored run; a change is a new contract version.
- An inconclusive result is reported as inconclusive, and every loss is reported.
- A claim names the browser and device it was measured on.

## Acceptance

[Kernel checks](kernel/kernel.test.mjs) verify seeded data and feed delivery. Scored acceptance does not exist until the contract is frozen.

## Non-goals

Ranking frameworks in general, or measuring Reploid's historical builds.

## Freedom

Any arm implementation that meets the page contract and passes the correctness gate.
