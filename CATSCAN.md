# CATSCAN: Gamma Repository

Component: `gamma`

Parent: none

## Target

Provide reproducible model, capability-transfer and algorithmic-composition research under verifiable contracts.

## Authority

Owns evaluation, distillation, composition, authorized compression research and evidence.
The [Python toolkit](gamma/CATSCAN.md) owns CLI workflows. The
[core package](gamma-core/CATSCAN.md) owns reusable primitives. [Applications](apps/README.md)
and [research projects](projects/CATSCAN.md) own their own release and study decisions.
See [architecture](docs/ARCHITECTURE.md) for dependency direction and the
[repository layout](docs/REPOSITORY_LAYOUT.md) for setup and recovery.

Doppler owns production inference, Doe compiler/runtime correctness, Reploid rooms,
and 256one production editor hosting.

## Scope

The supported Python commands `gamma` and `python -m gamma` share a
[dispatcher](gamma/cli.py). [`gamma.py`](gamma.py) is a compatibility launcher.
Research includes translation and WGSL distillation, SAME-R, Self-Transform
and algorithm solving. Gamma retains the evidence from the retired enwiki9 study.

## Contracts

- Input: [goals](README.md#project-goals), [intent](INTENT.md), pinned datasets and
[versioned algorithm goals and aliases](projects/algorithm_solver/contracts/algorithm_solver_goals_v2.json).
- Output: run contracts, qualification receipts, scoreboards and reproducible artifacts.

## Invariants

Verify accelerator compute before training/evaluation. Bind dataset, schedule and
device in named run contracts. Separate reporting from execution; preserve
originals, failures, complete costs and promotion authority. Goal relabeling
cannot change historical evidence or protected gates.
enwiki9 remains retired since 2026-10-08; only explicit owner reopening grants
research/execution authority.

## Acceptance

Applicable [engine tests](tests/test_engine_interface.py), [translation evidence](INTENT.md#evidence)
and [algorithm component gates](projects/algorithm_solver/CATSCAN.md#acceptance)
pass for the changed behavior. Archived [compression evidence](projects/enwiki9/contracts/research/v4/objective-contract.json)
remains preserved without authorizing execution.

## Non-goals

Production inference/editor hosting, cloud model serving, or unsupported capability claims.

## Freedom

Any implementation preserving these boundaries and its frozen acceptance contracts.
