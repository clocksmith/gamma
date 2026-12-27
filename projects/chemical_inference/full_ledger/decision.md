# Triangle 6 full-ledger decision

**Pause the two tested configurations.** The bounded computational audit found no challenged 10× result for either K=256 pooled Potts at N≥96 or sealed CMOS nanocavity redox. The result applies to the architectures, workload models, and cost assumptions in this audit. Reopen either configuration when evidence supports the break-even inputs below.

## Matched deliverable

Every paid attempt includes amortized fabrication and preparation, calibration, drive and anneal, enrichment, readout, and silicon verification. A successful attempt delivers the identical set of unique, verified digital states to RAM on either platform. Readout and verification pay for every reached candidate, including duplicates and enrichment false positives. Incomplete deliveries earn zero credit through the retry term. The scorer reports GPU cost divided by chemical cost in USD and wall-plug joules per verified solution. The dual-unit flag requires at least 10× in each unit on the same row. The audit also checks the legacy G3 interpretation of a 10× gain in one named measure. [Scorer](scorer.py) · [Consolidated results](report.json) · [G3](../G3.md)

| Track and assumption set | GPU/chemical, USD | GPU/chemical, wall-plug J |
| --- | ---: | ---: |
| 1, binary Ising, best ordinary reuse, leakage and dosing row | 6.69e-5× | 0.0416× |
| 1, N=128 with a billion routed tasks and one read per task | 0.0147× | 15.2× |
| 2, K=256, N=96, default dense Potts | 1.10e-7× | 8.39e-5× |
| 2, K=256, N=128, default dense Potts | 2.08e-9× | 1.59e-6× |
| 2, K=256, N=128, favorable matched equality-only Potts | 0.0267× | 20.9× |
| 2, K=256, N=128, dense pair controls priced at zero | 0.0518× | 40.6× |
| 3, K=64, 100 mW whole-chip phase cap, loaded fabrication | 1.13e-7× | 0.0157× |
| 3, K=256, 100 mW whole-chip phase cap, loaded fabrication | 9.93e-8× | 0.0137× |
| 3, same cap, K=64, fabrication priced at zero | 0.0327× | 11.5× |
| 3, same cap, K=256, fabrication priced at zero | 0.0287× | 10.1× |

These ratios are CPU-replayed model outputs. B5 provides measured CPU timings for the binary comparison. GPU cost, physical yield, fabrication energy, chip power, bandwidth, and sampler quality remain model inputs or sensitivities.

## What closed the openings

**Binary Ising.** The historical 4.90× figure is a best-read cost ceiling at N=64. It prices one correct answer per read and free programming. B5's measured N=96 follow-up gives 259.514 ms and a 28.83× ceiling on that same arithmetic. Once charged for the full funnel, the ordinary N=80/96/128 sweep misses. The N=128 energy-only corner assumes a billion routed tasks, zero binding-energy spread, and one read per task. Its per-attempt readout costs USD 2.75e-7, already above the USD 1.67e-9 per verified solution break-even. At the modeled yield, a billion reads need about 3.24e14 starting templates on average without copying. The independent challenge also found that correlated parents and finite survivor supply lower the modeled hit rate. [Track 1 evidence](track12_notes.md) · [B5 timings and scope](../ledger/b5/decision.md) · [6B challenge](challenge_report.md)

**K=256 pooled Potts.** Dense arbitrary pair tables and scalar equality interactions have separate GPU comparators. The energy-only equality corner assumes retained labels, zero binding-energy spread, up to 31.25 million independently routed tasks, and 3,451 GPU starts per task based on an unmeasured 0.002 hit probability. Holding the favorable assumptions fixed, ≥10× energy needs about 14.6 million routes and 465 million paid reads per batch. At a million routes, the N=128 equality corner falls to 0.705× energy. At maximum routing, dropping reliable label retention falls to 1.32×, and changing the assumed GPU hit rate from 0.002 to 0.02 falls to 2.08×. The 40.6× dense sensitivity also removes the cost of implementing arbitrary dense pair controls. 6B's independent calculation gave ≤2.75× USD even with free chemical setup and calibration plus perfect delivery, holding the other costs fixed. Reopen with measured route-level independent yield and retention on a fixed N≥96 instance and a measured restart curve for a matched GPU kernel. [Track 2 evidence](track12_notes.md) · [6B challenge](challenge_report.md)

**Sealed redox.** A 100 mW allowance for the TIA alone yields modeled chip loads of 151.5 mW for acquisition and about 640 mW for the digital phase. At a 100 mW whole-chip phase-average cap, the model lowers the TIA to 40 mW, stretches the digital phase to 5.90 µs, and holds the read-noise assumption fixed. With loaded fabrication it misses both units. At one million cycles and favorable nominal fused H100 throughput, the energy-only case can afford at most 0.207 J of fabrication and preparation per K=64 module or 0.0139 J per K=256 module. Dollar headroom is negative even at free fabrication under the priced operating assumptions. Published 4,096-pixel CMOS and 50 nm nanogap results support separate pieces of the proposal. The CMOS array uses row-decoded, column-parallel readout, and the nanogap device exchanges molecules with a reservoir. The independent-site fallback accepts only about 37% of uniform categorical updates as one-hot. Reopen with joint evidence for exclusive coupling, effective independent output rate, SNR at the power cap, and fabrication and lifetime within the break-even budget. [Track 3 and challenge](challenge_report.md) · [4,096-pixel CMOS](https://bioee.ucsd.edu/papers/A%2064%C3%9764%20High-Density%20Redox%20Amplified%20Coulostatic%20Discharge-Based%20Biosensor%20Array%20in%20180nm%20CMOS%20-%20Hall%20%28ESSCIRC%2C%202017%29.pdf) · [50 nm nanogap](https://repository.tudelft.nl/file/File_467980a1-de3d-4aec-9002-a68fcb97579c) · [H100 specifications](https://www.nvidia.com/en-us/data-center/h100/)

The machine-readable report pins the source and scorer hashes, replay commands, per-row scores, and the independent checks used for this decision.
