# CATSCAN: Reading orders

Parent: [Gamma research projects](../CATSCAN.md)

## Target

Decide, under a protocol frozen before each run, whether one model understands a file better by reading in order with rereading than by taking the whole file at the same budget.

## Authority

- Owns the [study protocol](STUDY_PROTOCOL.md) and this project's harness, scoring rules, freezes and sanitized results.
- Does not own the blind test files or answer keys, which stay outside this repository until the study closes.

## Scope

`projects/reading_orders/`.

## Contracts

- Input: the frozen protocol, and for each round a freeze commit that pins the runner, scorer, model, ceilings, margins and the hashes of the test files and answer key.
- Output: per-run records, blind scores per arm, and one of advanced, not advanced or inconclusive for each pattern.

## Invariants

- A freeze is pushed to the remote before its round's first run. A change after that is a new freeze.
- Readers never see the answer key, other runs or the blind store. A round whose isolation cannot be enforced is labelled development.
- The file is the unit of analysis. Decisions inside one file are not counted as independent files.
- The whole-file reference is reported beside the ranked arms, and every loss is reported.

## Acceptance

No round has run. The first acceptance evidence is the pilot freeze commit and the access test recorded before the pilot.

## Non-goals

Ranking models, or measuring agents that change code.

## Freedom

Any harness that implements the patterns as the protocol defines them and passes the freeze and access checks.
