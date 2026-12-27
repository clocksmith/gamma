# Triangle 6B independent challenge

This is a bounded CPU development audit at Gamma base `57ca82b77`. The Track 3 loaded cases miss the joint 10× gate. An energy-only margin appears with free fabrication and an assumed ideal coupler. The margins depend on GPU implementation and wall power. The sampler, comparator timings, physical lifetime and target yields remain unmeasured here.

## Verified output contract

Each Track 3 arm pays for an attempt that starts from the declared input, produces 8,192 candidate IDs, runs the same exact target-membership predicate, and delivers the same four distinct target IDs to RAM on success. An incomplete set or a system abort earns zero. In the model each output is an independent endpoint, with 0.0002 probability per target in the favorable rows. This is a synthetic fixture for ledger and retry arithmetic. A solver given the four target IDs could emit them directly. A performance experiment needs a hidden matched instance and an independent verifier.

The denominator is `4 × P(all four seen) × (1 − p_system_abort)`, which is the expected number of delivered unique verified results per paid attempt. The exact-set probability recurrence uses the count of distinct targets already seen. With system abort 0.001 it gives 1.68406 delivered solutions per attempt and attempt retry probability 0.57898. At half target mass these become 0.39071 and 0.90232. Check and readout costs still apply to all reached candidates, including repeated IDs and rejected IDs. Full attempt retry multiplies expected cost by 2.375× or 10.24× respectively under independent reruns. Correlated drift and exhausted devices can invalidate that renewal assumption.

## Track 3 sealed redox sampler

At `D = 7e−10 m²/s`, one diffusion leg takes 1.79 µs at 50 nm and 7.14 µs at 100 nm. A cycle at one electrode involves two legs. Using an illustrative interfacial rate of 0.1 m/s and no adsorption gives 4.57 and 16.29 µs per complete cycle. The frame is 5.56 µs at 180 kHz. The 100 nm condition integrates less than one complete cycle per molecule per frame on average. At 50 nm and 100 mobile molecules, the illustrative signal is 3.50 pA and 122 transfers per frame, with 9.1% relative count noise. At 100 nm and 20 molecules it is 0.197 pA and 6.82 transfers per frame, with 38% relative count noise. These are unit-Fano estimates. Poisson-like occupancy variation, if present, would separately contribute 10–22% across 100–20 molecules. Fixed total sealed inventory and repeated charge transfers are compatible with correlated redox states and sample-to-sample memory. [Kang et al., ACS Nano](https://pubs.acs.org/doi/10.1021/nn404440v), [Mathwig and Lemay, Electrochimica Acta](https://doi.org/10.1016/j.electacta.2013.05.142).

A fully parallel 100 mW array allocates 24.4 µW per channel and needs 737 million conversions per second before reduction. The 5 fA/√Hz input-current noise sensitivity gives 1.50 pA RMS per 5.56 µs boxcar, or 43% of the favorable current and 762% of the small-inventory 100 nm current. Routing, DAC, ADC, dynamic logit calculation, reference/control, calibration, verification and wall conversion all have explicit charges. A 256-channel array uses 16 read slots per 4,096-cavity acquisition. If 180 kHz is aggregate through a single converter, acquisition alone takes 22.76 ms per full array. The reported 95 mW 4,096-pixel CMOS precedent uses row decoding, column-parallel readout, a 26 kHz pixel buffer and micrometer-scale interdigitated electrodes. The sealed 180 kHz cavity array and its noise floor are open assumptions. [Sun et al., ESSCIRC](https://bioee.ucsd.edu/papers/A%2064%C3%9764%20High-Density%20Redox%20Amplified%20Coulostatic%20Discharge-Based%20Biosensor%20Array%20in%20180nm%20CMOS%20-%20Hall%20(ESSCIRC,%202017).pdf).

**Coupling.** An exclusive single-charge bank would give weights proportional to `exp(V_i / 25.7 mV)` under the specified equilibrium model. A shared shift preserves all logits' differences. Independent Bernoulli redox sites conditioned on exactly one hit have the same softmax, but for equal logits their best acceptance is `(1−1/K)^(K−1)`. That is 0.3708 at K=64 and 0.3686 at K=256, or at least about 2.7 local draws per accepted uniform update. The model gives the fallback perfect compaction and independent local retries. To suppress any extra occupied site below 1% with a symmetric pairwise penalty, the one-extra sector alone requires a penalty above approximately 225 or 261 mV for K=64 or 256, given one already occupied site. A 1 µm² electrode with illustrative 0.2 F/m² capacitance shifts by 0.80 µV per electron and needs about 32,000 electron charges for a 25.7 mV step. A one-electron thermal shift needs effective capacitance around 6.23 aF. This is a scale check on a passive shared counter electrode. A separate active lockout or physical exclusion mechanism would need its own demonstrated transition law, latency, energy and routing.

**Drift and lifetime.** With a 12-thermal-unit span, 8-bit DAC and 1.01 mV maximum residual drift at 1,000 cycles between calibrations, the deterministic per-logit error bound is 1.615 mV and the single-update TV bound is 0.0314. This bound excludes stochastic read error, crosstalk and nonstationarity. Repeated updates can accumulate error. A modeled fouling hazard of 10⁻⁶ per cycle leaves 99.0% mobile inventory at 10⁴ cycles and 36.8% at 10⁶ cycles, so larger reuse can improve amortization while degrading signal. The yield sensitivity is explicit and independent of the analog noise proxies. Bounded TV alone cannot certify rare-target mass at the fixture scale. A 1 µs local reset fits beside the read schedule. A full retry includes the original workload and all paid stages.

### Matched cost sensitivity

Each candidate pays for 96 serial conditional updates with a 32-feature dense projection. One array supports 64 K=64 groups or 16 K=256 groups. Both arms do categorical selection, check the same 8,192 candidates, and stage output. The modeled H100 uses device-resident batches, FP16 dense Tensor Core projection, ordinary GPU units for categorical reductions and RNG, on-device verification, and separate readout. It includes fused and materialized-logit paths, an assumed fast categorical case and a B200 sensitivity. H100 hardware limits use 3.35 TB/s and 989 dense FP16 TFLOP/s, half the 1,979 sparse peak. The 800/500 W wall scenarios, efficiencies, throughput, capacity costs, and actual achieved sampling throughput are assumptions. Faster specialized solvers remain relevant when the workload does not require the matched sampling policy. [NVIDIA H100 specifications](https://www.nvidia.com/en-us/data-center/h100/), [NVIDIA HGX reference design](https://docs.nvidia.com/reference-architectures/hgx-ai-factory-h100-h200-b200/components), [NVIDIA B200 hardware summary](https://images.nvidia.com/aem-dam/Solutions/documents/HGX-B200-PCF-Summary.pdf), [Triton fused softmax](https://triton-lang.org/main/getting-started/tutorials/02-fused-softmax.html).

These 50 nm, 100-molecule, 10⁶-cycle rows use the same target fixture and nominal fused H100. GPU/chemical ratios above 1 favor redox. Loaded cases price a sealed module at an assumed $100 and 1 kJ total prep, amortized per physical cycle, and a $0.10/h operating allocation plus power. Favorable rows assume zero fouling and exclusive coupling. Stress rows include independent-site rejection, 16-slot multiplexing, four frames, adsorption, fouling and half target mass.

| K | Redox case | Redox J / unique | Redox USD / unique | H100 J / unique | H100 USD / unique | GPU/chemical J | GPU/chemical USD |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | Loaded favorable | 7.307 | 0.7297 | 0.1144 | 8.265e−8 | 0.01566 | 1.133e−7 |
| 256 | Loaded favorable | 29.23 | 2.919 | 0.4014 | 2.899e−7 | 0.01373 | 9.93e−8 |
| 64 | Loaded stress | 90.18 | 8.483 | 0.1144 | 8.265e−8 | 0.001269 | 9.74e−9 |
| 256 | Loaded stress | 362.9 | 34.13 | 0.4014 | 2.899e−7 | 0.001106 | 8.49e−9 |
| 64 | Free fabrication | 0.01048 | 1.434e−6 | 0.1144 | 8.265e−8 | 10.92 | 0.05765 |
| 256 | Free fabrication | 0.04189 | 5.731e−6 | 0.4014 | 2.899e−7 | 9.58 | 0.05059 |

At nominal fused H100 throughput, the free-fabrication TIA break-even budgets for 10× energy are 120.2 mW at K=64 and 90.7 mW at K=256 with other modeled runtime terms fixed. Total non-fabrication wall budgets are 222 and 195 mW. At 100 mW TIA the remaining module preparation energy allowance at 10⁶-cycle life is 0.132 J for K=64 and already negative for K=256. The dollar headroom is negative at both K even with zero fabrication cost. Faster 500 W H100 sensitivity narrows the free-fabrication energy ratios to about 2.55 and 1.71. The favorable 7.07 µs physical round and 10⁶-cycle service limit yield roughly seven seconds of full-rate use. Availability, packaging, restart policy, parallelism, performance and lifetime need independent evidence before a physical gate decision.

The 100 mW TIA assumption prices 151.5 mW chip acquisition, about 640 mW in the modeled 0.5 µs drive phase, and 171 mW chip average. Wall runtime averages about 203 mW including conversion and calibration. As a stricter sensitivity, a 100 mW whole-chip phase-average cap with 40 mW TIA stretches the modeled digital phase to 5.90 µs at the same signal/noise assumption, 91.5 mW acquisition and about 109 mW non-fab wall average. Against nominal fused H100, the free-fab result is 11.52× J and 0.03269× USD at K=64 or 10.10× J and 0.02868× USD at K=256. Module energy headroom is 0.207 J and 0.0139 J respectively at 10⁶ reuse cycles. Dollar headroom remains negative. The cap prices scheduled phases, with off-chip calibration energy paid separately. Circuit transients and bandwidth at the reduced TIA power still need measurement.

## Tracks 1 and 2 challenges

For binary pooled reuse, a first-order relaxation curve sees 302, 762 and 4,838 s time constants at N=80, 96 and 128 under the stated proxy. The 900 s cap puts N=128 at 0.186 of the assumed mean. Sixteen equal-rate sequential steps with the same total mean produce much smaller completion there. Even the simpler one-mode model assumes fresh parent templates for independent draw credit. As a sensitivity, 10% parent refresh reduces hit probability at N=128 from 0.993 to 0.452 at leakage 10⁻⁶ and from 0.0520 to 0.00681 at leakage 10⁻⁴ for 32 reads. At 10⁻⁶ leakage the mean starting pool needed for 32 million survivor reads rises from approximately 1.00e12 at N=80 to 2.74e13 at N=128 under the proxy. This is a separate finite-template calculation for evenly allocated routes without copying. With copying, the number of distinct parents and how they are sampled determine effective search coverage.

An additive free-energy offset common to all states has no effect on their normalized probabilities. Independent exchangeable offsets on a uniform target set preserve the expected per-label mass under symmetry while changing per-lot masses. Thus a uniform disorder discount is a sensitivity assumption. An actual disorder or kinetic wall needs measured differential, correlated errors and an initial-state and relaxation model.

At a 1 µM shared species ceiling with equal allocation, the per-species budgets are 15.625 nM at K=64 and 3.906 nM at K=256. At an assumed second-order association rate of 10⁶ M⁻¹s⁻¹ that gives serial 96-step times of 6,144 and 24,576 s. Those times describe one concentration-limited path with the specified shared ceiling, independent of mixing proof. Four species per label increase the times another fourfold. A shared 4× concentration dilution preserves ideal softmax ratios and can still slow mixing. Additional ceilings on differential activity, pair species and loading must be supported separately. Leakage is a conditional false-survival probability and remains fully charged downstream. Independent draw counts can hold only under conditions that keep enough independent survivors. These are computational stress cases for the declared inputs.

### Pinned 6A replay

The superseding freeze was copied by verified SHA-256 into a clean temporary snapshot with the B5 report and scorer. The original shared paths changed during the first freeze, so the isolated superseding replay provides the evidence below. All 19 upstream CPU tests passed. Independent decimal accounting, the kinetic and survivor checks, and the concentration and FP16 table checks reproduced 119 Track 1 and 600 Track 2 rows. Zero passed both units. The earlier G3 free-programming, one-read dollar ceilings reproduce as 11.88×, 28.83× and 169.74× for N=80, 96 and 128. N=80 interpolates B5 timing and N=128 extrapolates it. The N=96 point includes the pinned hardest-instance CPU replay. Those optimistic historical ceilings use the measured B5 CPU control. The dual-unit replay uses the modeled optimized GPU. [G3 decision](../G3.md), [B5 replay](../ledger/b5/decision.md).

| Frozen scenario | Best GPU/chemical USD | Best GPU/chemical J | USD ceiling with free fabrication, free calibration and perfect delivery |
| --- | ---: | ---: | ---: |
| Track 1 binary, capacity sweep | 0.01466 | 15.20 | 0.05030 |
| Track 2 dense, ordinary sweep | 0.001565 | 1.276 | 2.745 |
| Track 2 scalar equality, ordinary sweep | 0.02672 | 20.94 | 1.419 |
| Track 2 zero-price dense pair controls | 0.05180 | 40.59 | 2.745 |

The last column holds the remaining per-attempt costs and each GPU row fixed. It is a scoped sensitivity ceiling. At N=128 K=256, explicit dense coupling takes 16,777,216 pair channels and about 33.62 MB of FP16 coefficient storage per task, while the matched degree-four scalar equality model uses 256 pair channels and 66,048 bytes. The dense defaults at N=96 and 128 K=256 fall to 1.10e−7× and 2.08e−9× dollars. Under 6A's fixed-total-dose model conditional occupancy is unchanged by splitting the dose among K equal-affinity labels. The chance of a productive encounter with a designated label falls from 0.755 at K=64 to 0.296 at K=256 for 900 seconds. This K penalty depends on how labels are refreshed. Permitting label retention is consequential.

The favorable scalar equality energy corner assigns 32 reads each to 31.25 million routed tasks. At N=128 K=256 with target-label retention and a resident GPU the energy gain is 20.93×. Reducing routing capacity to one million tasks brings it to 0.705×. Removing label retention gives 1.319× at the large route cap and 0.0444× at a million tasks. In the vacancy-sensitive large-route case, requiring 10% parent refresh lowers the modeled 32-read hit probability from 0.0630 to 0.00830 and the energy ratio to 0.174×. At the favorable retained-label point the per-read precision is 0.9975, so the same correlation stress barely changes the ratio. Without copying, the two Track 2 energy corners use 10⁹ survivor reads and need about 2.47e12 independent starting templates at the modeled mean. The Track 1 one-read energy corner requires about 3.24e14. These templates must also reach the correct routed tasks. Neither requirement follows from the readout cap.

The Track 2 GPU control prices resident and staged FP16 tables, cached lookup, batched starts and a fused categorical path. Equality residency saves little in the peak row because its modeled kernel takes 2.32 s per 128-task launch at 3,451 starts per task. That number assumes a 0.002 hit rate and a 128-sweep policy. The four-site check returned 23 passing candidates and one unique answer for each K. The fixture's known target and isolated optimum do not give large-instance hit rates. In an actual comparison, a cached unary policy that adjusts only the active neighbor labels, fused FP16 arithmetic with accurate accumulation, or an independently verified optimizer can tighten the GPU bar. For dense arbitrary pair tables, gather traffic and exponentials need direct measurement. Tensor Core peak alone cannot price that kernel. The Track 1 weighted GPU packing model similarly needs identity and matched-reliability checks against the fixed-point B5 objective. The modeled energy-only headroom matters to the project's single-metric milestone. The stricter audit requires a simultaneous dollar and energy gain and the sweeps give no such result. [Gamma chemical inference goals](../GOALS.md).

| Pinned artifact | SHA-256 |
| --- | --- |
| [Track 1 model](track1_scaling.py) | `52db1891764e796a25ee9b0273db12fa9927b73786246276c91ededa408d0f3f` |
| [Track 1 tests](test_track1_scaling.py) | `d4b8d67c182f5dbf3c2218e5468467ae0b34d6a8a055cb3e9c78755286d1f0ed` |
| [Track 2 model](track2_potts.py) | `5b745f0f46e5a3cc8c07e801029cb12e081d3bef8237ae249812bfb08b8ae052` |
| [Track 2 tests](test_track2_potts.py) | `f8a6f6118f69f015ea99022902438b094f8174f9079bf1121e2afba015a14450` |
| [6A notes](track12_notes.md) | `7e2c37f78f102ceb8daab3417dd10c2e2f63c7cd0f29450474162646efcfc8b7` |
| [Scorer](scorer.py) | `e0e5037a2539172b7ca21e700f2381940891fe89eb417feb533fc1a38922fd91` |
| [B5 report](../ledger/b5/report.json) | `31fc8980cd1105ad92c3f8537e66b235effd4c739d5d57b4d2d0c34a16870b9f` |
| Track 1 replay JSON | `c3f117eac7601e49c98fdc5ae212312ca4803c84c77aeac4b4e09b9d4ed20e37` |
| Track 2 replay JSON | `e1946a648efe9ecb1db272b7757631cf32e0b887e563be8d1c5ec2da47801792` |
| Independent replay JSON | `37f92acdc46c8abbc6b13d33271298d52201e44635d3b6e33af7ded83c186da4` |

## Replay

Run from Gamma root. All commands below are single-core, standard-library Python. Core 2 was available on this Orin run.

```sh
taskset -c 2 python3 -B -m unittest \
  projects.chemical_inference.full_ledger.test_track3_redox \
  projects.chemical_inference.full_ledger.test_challenge_tracks12 \
  projects.chemical_inference.full_ledger.test_track1_scaling \
  projects.chemical_inference.full_ledger.test_track2_potts \
  projects.chemical_inference.full_ledger.test_scorer
taskset -c 2 python3 -B -m projects.chemical_inference.full_ledger.track3_redox
taskset -c 2 python3 -B -m projects.chemical_inference.full_ledger.track3_redox \
  --canonical optimistic-exclusive-k64-h50-m100-b1000000 > /tmp/tri6b-track3-canonical.json
taskset -c 2 python3 -B -m projects.chemical_inference.full_ledger.scorer \
  /tmp/tri6b-track3-canonical.json
taskset -c 2 python3 -B -m projects.chemical_inference.full_ledger.track1_scaling \
  --sweep --capacity-sweep > /tmp/tri6b-verified-track1.json
taskset -c 2 python3 -B -m projects.chemical_inference.full_ledger.track2_potts \
  --sweep > /tmp/tri6b-verified-track2.json
taskset -c 2 python3 -B -m projects.chemical_inference.full_ledger.challenge_tracks12 \
  --reprice /tmp/tri6b-verified-track1.json c3f117eac7601e49c98fdc5ae212312ca4803c84c77aeac4b4e09b9d4ed20e37 \
  --reprice /tmp/tri6b-verified-track2.json e1946a648efe9ecb1db272b7757631cf32e0b887e563be8d1c5ec2da47801792 \
  > /tmp/tri6b-verified-reprice.json
```
