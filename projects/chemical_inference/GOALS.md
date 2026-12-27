# GOALS: Chemical Inference

[INTENT](INTENT.md) · [PROTOCOL](PROTOCOL.md) · [README](README.md)

The Mission restates the owner's December 24, 2026 challenge. Milestones, the order of work and the finish line are an assistant's proposed research plan by Triangle 6, not adopted results.

PICK #128 copies Milestones, Order of work and Finish line from this file. Change them here.

## Mission

Compile useful inference objectives into chemistry and let autonomous physical dynamics explore candidate latent states cheaply and concurrently, with silicon used mainly at the boundaries. Find out as cheaply as possible whether any version of this can beat digital computation, and say so plainly if it cannot.

## Who benefits

Researchers and inference operators with expensive, highly parallel search or sampling workloads. Potential applications and demand are not known. A clear negative result saves a laboratory's time.

## Gates

Canonical decision gates for this project ([PROTOCOL](PROTOCOL.md), [G3](G3.md), and [full_ledger/scorer.py](full_ledger/scorer.py) point here; do not duplicate conflicting rules elsewhere):

- **Gate A — Existence & Fidelity (no economic veto).** Prove—first in physically faithful simulation on real model weights/tasks, then in a low-cost benchtop cell (with separate approval)—that autonomous chemical dynamics execute useful inference (e.g., neural projection, Boltzmann-softmax sampling, or high-leverage bulk readout) with matched output fidelity, without repeatedly reading intermediate states back into silicon. Do not reject a Gate A architecture with day-one wet-assay dollar pricing against mature GPUs.
- **Gate B — Scaled Advantage (broad single-dimension bar).** Owner rule (2026-12-26): a candidate clears the arithmetic screen (`meets_10x_arithmetic`) when it beats the strongest matched digital baseline by at least `10×` in **any** real dimension—cost (`usd`), wall-plug energy (`wall_plug_j`), scalability, throughput/latency, or solution quality—at matched verified deliverables (`passing_units` lists which dimensions cleared; `meets_10x_dual_unit` is tracked separately as informational only). Per [INTENT](INTENT.md), no gate passes on assumed, extrapolated, or unverified numbers.

## Milestones

Three independent claims. Each needs its own evidence.

1. **M1, programmable search.** A fixed chemistry, programmed only through coordinate-local reagent controls, samples or searches a specified objective it has not seen before. Showing that a reaction network relaxes is not enough: the objective must be the one that was asked for, under dosing error, cross-talk and binding-energy spread.
2. **M2, physical enrichment.** Rare correct states are recovered from a large population without reading every candidate. This is the undemonstrated part. Yield and enrichment both count, and passes multiply only when a surviving decoy is challenged again.
3. **M3, whole-system advantage.** The complete system beats a serious digital baseline after encoding, separation, readout and consumables. An 8 to 16 variable simulation cannot show this: exact enumeration there is at most 65,536 states.

## Order of work

1. **Ledger.** Before simulating, compute for each candidate task the replica rate, bits of search bought, readout cap, reagent cost and strongest digital solver, with a status and source on every input.
2. **Exactness.** Derive an equilibrium scaffolded reaction network as the reference and prove what it samples: conservation, detailed balance and the exact spin marginal, on sparse, non-planar frustrated instances compiled by coordinate-local controls. Compare a driven design only after this; do not assume its stationary distribution matches the objective.
3. **Kinetics and noise.** Simulate exact event dynamics with held-out instances and seeds, dosing perturbations, cross-talk and binding-energy spread. Report fidelity, mixing and events per independent sample against matched digital samplers.
4. **Funnel.** Model selection and readout: what a sealing-and-digestion pass, repeated passes and sequencing depth can recover, for targets with and without unsatisfied constraints.
5. **Decision.** Write one go or no-go: the single bench measurement worth a laboratory's time with its pass thresholds frozen beforehand, or the reason no candidate survives.
6. **Bench.** Only with a qualified laboratory and separate approval. Outside this project's authority.

## Finish line

The finish line moves forward in this order.

- **First, digital.** Two independent implementations agree on frozen, hashed cases about what the reference chemistry samples (M1) and what a selection funnel can recover (M2); every ledger number is sourced or flagged; and the decision in step 5 is written.
- **Then, physical.** A qualified laboratory measures enrichment and yield, then programmed sampling.
- **Next.** A statistically credible improvement in total cost, energy or elapsed time per verified answer, at matched quality and reliability, against the strongest applicable digital baseline (M3).
- **Stretch.** Beat datacenter-scale digital inference for a meaningful workload.

None has been established.

## Cost and distribution

Measure complete input encoding, materials, equipment amortization, energy, parallelization, verification, output recovery and waste handling. Molecular orthogonality, available independent controls and kinetics constrain scaling; molecule or droplet counts alone are not useful inference throughput. The [ledger](ledger/ledger.md) holds the current arithmetic. Commercial distribution and economics remain unknown.

## Owner decisions

- 2026-12-24: the challenge quoted in [INTENT](INTENT.md).
- 2026-12-24: "create this project in the right place in deco as the most imoprtant project youve ever worked on". It lives here as its own Gamma lane.
- 2026-12-24: "start triangle 6 with 2 oipus suub agent sin the deco mesh you can be C and the subagents can be A and B, on the deco mesh". The [README](README.md#triangle-6) records the seats.
- 2026-12-26: "yes we need to define how we get the prefill from the silicon to the chemical phsyical surface, and then how we map back out the chemiscal and phsyical properties of the reaction to do the decode". See the [proposed interface](PREFILL.md).
- 2026-12-26: "publish the simulators and all your ideas orgsanized concepts". See the [freeze record](README.md#freeze-record) for what that ended, and the [concepts](CONCEPTS.md).
- 2026-12-26: "this is broad, its not strickyl less, its in any way more calable, efficient, perofmrant, etc" / "fix that gate" / "fix it , consolidate, dedupe". Consolidated into [Gates](#gates) above (Gate A existence/fidelity separated from Gate B single-dimension scaled advantage).

Waiting on the owner:

- What counts as inference if the only task with room is selection on an objective fixed by physics instead of learned.
- Approval and a qualified laboratory before any bench measurement.
