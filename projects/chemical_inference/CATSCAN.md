# CATSCAN: Chemical inference

Parent: [Gamma research projects](../CATSCAN.md)

## Target

Decide, with independently reproduced models and a sourced cost ledger, whether any chemical design for inference is worth a qualified laboratory's bench test, and name that test.

## Authority

- Owns the [protocol](PROTOCOL.md), the [ledger](ledger/ledger.py) and its parameters, the development cases, the scorer and this project's results.
- Does not own laboratory work, purchases or any claim about a physical system. Those need a qualified laboratory and the owner's separate approval.
- Does not own PICK #128's Need or Target, which are the owner's challenge.

## Scope

`projects/chemical_inference/`. Separate from Inkling and Self-Transform.

## Contracts

- Input: the frozen [protocol](PROTOCOL.md); [`ledger/parameters.json`](ledger/parameters.json), where every number has a status and a source; and case files in the protocol's two schemas.
- Output: per-case result files, a pass or fail for gates G1 and G2, the [candidate-task ledger](ledger/ledger.md), and one G3 decision.

## Invariants

- The three milestones in [GOALS](README.md#milestones) are separate claims. Evidence for one is never reported for another.
- No gate passes on an input whose status is assumed, extrapolated or unverified.
- Builder, holdout author and scorer are separate seats. Cases, scorer and thresholds are frozen and hashed before any comparison.
- A simulated result is never reported as a physical one.

## Acceptance

`python3 run_checks.py` passes from the project folder. No gate has run. The first acceptance evidence is the protocol freeze in the [README](README.md#freeze-record).

## Non-goals

Laboratory recipes, purchases, scale-up, or a claim that a datacenter advantage has been shown.

## Freedom

Any implementation that meets the protocol's definitions and file formats with the standard library alone.
