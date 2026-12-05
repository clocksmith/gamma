# CATSCAN: UI default bench

Parent: [Gamma research projects](../CATSCAN.md)

## Target

Decide, under materials frozen before scoring, whether fresh agents ship and change browser apps better on the vanilla starter than on the React starter. Agent-written code only.

## Authority

- Owns the [study protocol](STUDY_PROTOCOL.md), [Stage 0](stage0/README.md) (briefs, simulators, runner, freeze record), the [Reploid case study](case_study_reploid/README.md) record, and the draft runtime contract and kernel.
- Does not own the starters, which live in their own repositories and are pinned by commit, or the hidden checks and change requests, which stay outside this repository until scoring ends.

## Scope

`projects/ui_default_bench/`.

## Contracts

- Input: [stage0.json](stage0/stage0.json) (model, pins, limits, thresholds) and [SEALED.json](stage0/SEALED.json) (hashes at the freeze). The draft pilot's inputs are the [contract](CONTRACT.md), its [machine-readable form](contract.json) and the [kernel](kernel/).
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
