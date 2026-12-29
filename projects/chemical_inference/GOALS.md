# GOALS: Chemical Inference

[INTENT](INTENT.md) · [PROTOCOL](PROTOCOL.md) · [README](README.md)

The Mission restates the owner's December 24, 2026 challenge. The architecture, milestones and candidate order describe the research plan. Results and their provenance are recorded separately.

This page presents the Milestones, Order of work and Finish line referenced by PICK #128.

## Mission

Develop a physical inference system in which chemistry performs useful computation. Transduce human or machine input into physical signals, transform those signals through a replaceable chemical core, and recover meaningful encoded, visual or auditory output. Silicon may encode, calibrate, verify and render at the boundaries. The chemical core must perform the inference claimed for it, including autonomous latent trajectories between the input and output boundaries. Find the smallest reproducible evidence of advantage, or retire the candidate.

## Who benefits

Researchers and inference operators with expensive, highly parallel search or sampling workloads. Potential applications and demand are not known. A clear negative result saves a laboratory's time.

## Architecture

1. **Input and prefill.** A bounded, coordinate-local encoder transduces input to physical controls. Each control depends on a bounded set of input coordinates. The encoder performs no global optimization and contains no hidden answer. See [PREFILL](PREFILL.md).
2. **Chemical inference core.** A reusable, swappable core maps physical inputs to a specified conditional distribution over ordered tokens, tuples or meaningful sensory states. Measure the target joint dependence within a coupled instance, independence across repeated draws after reset and among channels designated independent, capacity, kinetics and drift. Claims apply to the measured mapping and workload.
3. **Output, enrichment and readout.** Characterize direct physical output and any digital decoding or rendering. Preserve joint identity across enrichment and readout. Measure the fidelity and full cost of every required boundary operation.

A versioned physical I/O profile specifies units and ranges, channel addresses, timing and bandwidth, dynamic range, noise and crosstalk, reset, calibration, valid and invalid signals, wall power and cost. Demonstrate modularity with a core swap that preserves external interface and output semantics. Charge any adapter to the candidate. Existing reference models and frozen studies retain their recorded contracts and results. [PROTOCOL](PROTOCOL.md)

## Candidate order

1. **Modular cartridge.** Start with 16 electrical or optical channels in a ChemSlot-style interface. Increase to 256 only after demonstrating the independence required by the contract and measuring crosstalk.
2. **First falsifier.** Evaluate a sealed redox/electrochemiluminescence (ECL) candidate for categorical stochastic sampling. For the proposed warm-up, freeze 100 unseen logit vectors and a total variation target of at most 0.10. Preregister the category count, valid outputs and aborts, the matched software control, per-vector and aggregate decisions, uncertainty, the reset interval and the effective independent sample count. Measure the distribution, noise, reset, drift and wall energy. To attempt M1, extend the warm-up to correlated multi-token conditional distributions with the strongest applicable software controls. The proposed 50,000 cycles, 72 hours, `$110` and any intrinsic or peripheral energy estimates are unverified engineering targets. The assay requires a separately authorized qualified lab.
3. **Alternative cores.** Use photosensitive Belousov–Zhabotinsky coupling as a fallback physical proof of coupling, with oscillation periods and aging in the ledger. One published setup reported roughly 250–350 second periods. Keep the DNA scaffold as an independent programmable-search track. Compare the candidates on measured physics under the same applicable contract. [Chemical oscillator experiment](https://doi.org/10.1063/1.4922056) · [Chemical inference concepts](CONCEPTS.md)

A candidate has to demonstrate the programmed distribution directly. Nernst or Tafel relations and current conservation alone do not establish calibrated softmax. Capacity means distinguishable states accessed at the required fidelity and rate. A nominal `K^L` configuration count or pixel count does not measure it.

## Gates

Canonical decision gates for this project ([PROTOCOL](PROTOCOL.md), [G3](G3.md), and [full_ledger/scorer.py](full_ledger/scorer.py) point here; do not duplicate rules elsewhere):

- **Gate A — Existence & Fidelity (no economic veto).** Establish—first in physically faithful simulation, then in a qualified laboratory with separate approval (Order of work step 6)—that autonomous physical dynamics execute the requested inference task with matched output fidelity, with silicon used mainly at the boundaries. Do not reject a Gate A architecture with day-one wet-assay dollar pricing against mature GPUs.
- **Gate B — Scaled Advantage (any real dimension).** Under the owner's 2026-12-26 rule, advantage counts on **any** real dimension: cost, energy, scalability, throughput/latency, or solution quality. As the project's screening threshold (*choice*, carried from G3), a candidate clears the arithmetic screen (`meets_10x_any_unit`) when it beats the strongest matched digital baseline by at least `10×` on any measured axis at matched verified deliverables (`passing_units` lists cleared axes; `meets_10x_dual_unit` is informational only). Today [full_ledger/scorer.py](full_ledger/scorer.py) automates two axes (`usd`, `wall_plug_j`); scalability, throughput/latency, and quality require explicit matched definitions before a row can pass on them. Per [INTENT](INTENT.md), no gate passes on assumed, extrapolated, or unverified numbers.

## Milestones

Each of the three claims needs independent evidence.

<!-- goals: generated from the private Mesh registry -->
1. **M1, programmable search.** Use coordinate-local controls on a fixed core to specify an unseen objective at matched fidelity. Demonstrate a physically meaningful coupled transformation or conditional joint law. Use independent blank, blocked, shuffled and strongest applicable digital controls. Quantify dosing, noise, crosstalk and drift.
2. **M2, physical enrichment.** Recover rare states physically while preserving joint identity and avoiding exhaustive candidate readout. Report absolute true yield, decoy survival, every paid read and each pass's effect on the survivors. Compound enrichment only when the next pass actually challenges the surviving decoys. Evidence for M2 requires a physical rare-state recovery step. Report direct readout and pad competition under their measured endpoints.
3. **M3, whole-system advantage.** Compare the same verified deliverable at matched fidelity and reliability. Charge input encoding and transduction, preparation, reaction, enrichment and separation, readout, verification, reset, waste, failures, digital adapters and rendering, plus equipment, consumables and elapsed time. Use the same frozen instance, encoding, verifier and deduplicated target set in RAM on both sides of the [canonical scorer](full_ledger/scorer.py). Bill rejected candidates and duplicate checks, and assign zero credit to incomplete deliveries that require retry. Sensory outputs require a matched observable endpoint and remain outside the current RAM scorer.
<!-- end goals -->

## Order of work

**Current direction, from 2026-12-27:** the physical ChemSlot falsifier comes first. New digital searches and economics work are frozen; see [Owner decisions](#owner-decisions). Steps 1 to 4 describe the method and stay on record. They are not the next work for the ChemSlot candidate.

- **Now:** step 5, then step 6, which still needs a qualified laboratory and separate approval. Show that the chemistry can reliably sample unseen inputs, then demonstrate correlated multi-token inference.
- **Before ordering hardware:** independent review must pass. The [decision record](round2/round2_decision.md) holds the review status.
- **Economics:** reopen only when there is physical evidence.

1. **Ledger and physical contract.** Fix the workload, output semantics and I/O profile. Record the strongest digital baseline, bottlenecks and a source and status for each ledger input.
2. **Exact digital models and controls.** Use two independent implementations of the reference and controls on frozen cases. For the equilibrium scaffold, derive conservation, detailed balance and the exact spin marginal on held sparse, non-planar frustrated instances. Check a driven candidate against the specified distribution without assuming it follows equilibrium.
3. **Kinetics, noise and reset.** Screen held-out instances and seeds for fidelity, mixing, drift, crosstalk, independence, events per independent draw and the cost of reinitialization.
4. **Recovery and selection.** Model or test which states a physical enrichment and readout funnel can recover, including absolute yield, decoy survival, joint identity and limits on reads.
5. **Decision.** Freeze one cheap, reproducible falsifier and its pass criteria, or document why the candidate should be retired. Keep builder, independent challenger and scorer separate, with hashed cases, thresholds and matched receipts.
6. **Bench.** A qualified laboratory and separate approval are required. Bench execution is outside this project's authority.

## Finish line

The four stages move forward in this order. For the ChemSlot candidate, new work on the digital stage is frozen and the physical demo is next; see [Order of work](#order-of-work). The digital stage is not thereby complete.

- **Digital proof.** Two independent implementations agree on frozen, hashed M1 and M2 cases for each claim pursued. Source or flag every ledger entry and select the smallest falsification test.
- **Qualified physical demo.** Demonstrate the specified physical coupling and core swap, with stochastic evidence where applicable. Establish enrichment and recovery independently if claimed. For the existing scaffold route, measure enrichment and yield before programmed sampling.
- **Measured whole-system advantage.** Demonstrate a statistically credible measured advantage at matched verified output fidelity and reliability against the strongest applicable digital baseline using the relevant Gate B axis and its 10× screen.
- **Datacenter-scale stretch.** Beat datacenter-scale digital inference for a meaningful workload.

None has been established.

## Cost and distribution

Measure complete input encoding, materials, equipment amortization, energy, parallelization, verification, output recovery and waste handling. Molecular orthogonality, available independent controls and kinetics constrain scaling; molecule or droplet counts alone are not useful inference throughput. The [ledger](ledger/ledger.md) holds the current arithmetic. Commercial distribution and economics remain unknown.

## Owner decisions

- 2026-12-24: the challenge quoted in [INTENT](INTENT.md).
- 2026-12-24: "create this project in the right place in deco as the most imoprtant project youve ever worked on". It lives here as its own Gamma lane.
- 2026-12-24: "start triangle 6 with 2 oipus suub agent sin the deco mesh you can be C and the subagents can be A and B, on the deco mesh". The [README](README.md#triangle-6) records the seats.
- 2026-12-26: "yes we need to define how we get the prefill from the silicon to the chemical phsyical surface, and then how we map back out the chemiscal and phsyical properties of the reaction to do the decode". See the [proposed interface](PREFILL.md).
- 2026-12-26: "publish the simulators and all your ideas orgsanized concepts". See the [freeze record](README.md#freeze-record) for what that ended, and the [concepts](CONCEPTS.md).
- 2026-12-26: "this is broad, its not strickyl less, its in any way more calable, efficient, perofmrant, etc". Recorded in [Gates](#gates) above.
- 2026-12-27: authorized publication of the revised Triangle 6 goals.
- 2026-12-27, 20:20:50 ET: "But we're reaching diminishing returns. T6 has run 111 waves without demonstrating physical inference. More digital searches won't establish Gate A. I'd freeze this line of investigation after independent replay and redirect T6 toward the inexpensive 16-channel physical ChemSlot falsification experiment. Prove the chemistry can reliably sample unseen inputs first, then demonstrate correlated multi-token inference. Only revisit economics once there is actual physical evidence." From the owner's message in Antigravity session `96835f74-6438-420f-817a-d6a70f4232c2`, step 3946. It is worded as a recommendation. Triangle 6 has worked to it since Wave 112. Recorded in [Order of work](#order-of-work); M1 to M3 are unchanged.
- 2026-12-27, 20:51:26 ET: "Let’s keep T6 on Wave 112 and make the physical experiment the next milestone." Same session, step 4147.
- 2026-12-27, 21:21:42 ET: "don't order T6 hardware until independent review passes." Same session, step 4269.

Waiting on the owner:

- What counts as inference if the only task with room is selection on an objective fixed by physics instead of learned.
- Approval and a qualified laboratory before any bench measurement.
