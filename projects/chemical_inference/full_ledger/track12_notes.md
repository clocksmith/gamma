# Triangle 6 Tracks 1 and 2

This bounded development audit compares modeled dollars and wall-plug joules per unique state verified in silicon and returned to RAM. Each workload is one independently routed objective with a single assumed qualifying state. All paid attempts include readout and checking of rejects and duplicate candidates. The tiny Potts fixtures have actual uniquely qualifying states and independent energy replays. The full-size cost rows model an assumed one-state target and a calibrated probability of reaching it. They provide sensitivity estimates for future matched workloads.

## Results

Ratios divide digital cost by chemical cost. Values above one favor chemistry. Gate arithmetic requires at least 10 in each unit on the same matched row.

| Track | N | K | Chemical USD / verified | Chemical J / verified | GPU USD / verified | GPU J / verified | USD ratio | J ratio |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 80 | 2 | 2.53e-4 | 0.405 | 1.39e-9 | 0.00109 | 5.48e-6 | 0.00269 |
| 1 | 96 | 2 | 2.80e-4 | 0.441 | 2.99e-9 | 0.00272 | 1.07e-5 | 0.00618 |
| 1 | 128 | 2 | 2.38e-3 | 3.67 | 1.67e-8 | 0.0167 | 7.02e-6 | 0.00456 |
| 2 | 64 | 64 | 0.0903 | 120 | 3.90e-7 | 0.398 | 4.32e-6 | 0.00331 |
| 2 | 64 | 256 | 1.43 | 1,897 | 1.99e-6 | 2.03 | 1.40e-6 | 0.00107 |
| 2 | 96 | 64 | 0.733 | 977 | 5.84e-7 | 0.595 | 7.96e-7 | 0.000610 |
| 2 | 96 | 256 | 27.3 | 36,302 | 2.99e-6 | 3.05 | 1.10e-7 | 8.39e-5 |
| 2 | 128 | 64 | 48.5 | 64,542 | 7.78e-7 | 0.793 | 1.61e-8 | 1.23e-5 |
| 2 | 128 | 256 | 1,916 | 2.55e6 | 3.98e-6 | 4.06 | 2.08e-9 | 1.59e-6 |

The 90-row Track 1 reuse, leakage and dosing grid peaks at 6.69e-5 in dollars and 0.0416 in energy versus the modeled GPU. The 24-row capacity grid includes one routed instance per readable candidate, zero binding-energy spread, 25 reuses and leakage 1e-6. At 128 spins, that favorable one-read case reaches 0.0147 in dollars and 15.2 in energy with a billion routed objectives per batch. The model requires evidence for that routing capacity and yield. The 576-row Track 2 sweep covers dense and equality-only interactions at N=64, 96 and 128 for both K. The dense sweep peaks at 0.00157 in dollars and 1.28 in energy. The equality-only sweep peaks at 0.0267 in dollars and 20.9 in energy. Zeroing only the chemical cost of dense pair controls in an 18-row favorable sensitivity raises the best ratios to 0.0518 in dollars and 40.6 in energy. The latter two peaks occur at N=128 and K=256 with a 0.002 assumed digital hit probability per start and ideal retained labels. Neither track reaches the two-unit gate in its audited grid.

## Track 1 anchoring and walls

The [G3](../G3.md) one-read ceiling uses USD 250 per billion useful reads and USD 0.10 per CPU-hour. The exact B5 batch maxima are 17.0142 ms for 48 spins and 44.0845 ms for 64, giving 1.89047x and 4.89828x. The [B5 measured 96-spin follow-up](../ledger/b5/report.json) includes a 291-start maximum of about 259.5 ms at a per-instance miss target of 0.001. The legacy arithmetic with the 64-to-96 interpolation gives 11.88x at 80 and 28.83x at 96. The 128-spin legacy projection gives 169.74x and is highly sensitive to the slope. The CLI also emits a separate continuation of the 48-to-64 slope. B5 measured wall time on fixed inputs. The historical ceilings assumed one useful answer per read and free chemistry setup. [B5 methods and decision](../ledger/b5/decision.md)

Under the full ledger, the chemical/B5 CPU dollar advantage is 0.0117x at 80, 0.0258x at 96 and 0.0178x at 128. The assumed 20 W B5 wall-power scenario gives 5.28x, 11.8x and 8.34x in joules. The GPU comparison models weighted bit-packed proposals and stages the input, candidate selection, RAM output and check. Its 16 effective lanes, 48 equivalent integer operations per packed update and 15 T equivalent integer ops/s are assumptions. The B5 proposal and restart budgets are transferred to that kernel as a workload proxy. A matched weighted GPU implementation and its hit probability still need measurement. The 80-spin B5 control interpolates log time and restart count between the 64 and 96 measurements. The 128-spin control extrapolates that slope. The B5 time already includes independent reread and score.

The chemical scenario starts with ideal qualifying mass 1e-3 at N=64 and halves it every 16 spins. It multiplies this by a size-dependent attenuation using binding-energy spread and log-dose variance, and by the probability of relaxing within the anneal window. These are scenario functions. The assumed 120 s relaxation time doubles every 12 spins beyond 64. The 900 s limit starts binding at N=80 on the audit grid. At N=96 the kinetic factor is 0.693 and the disorder factor is 0.0224. At N=128 they fall to 0.170 and 0.00633, giving about 0.47% read precision and 86.8% effective retry at the default leakage. Reuse applies only to scaffold fabrication/preparation. The default is 15 thermal cycles, with 10 and 25 also scored. The default interprets 2% dosing variance as relative variance 0.02. The sweep also checks a 2% coefficient of variation, for which the relative variance is 0.0004.

## Track 2 coupling and compute

The full-size models use 64, 96 or 128 categorical sites on degree-four graphs and one K-way codebook label per site. The dense model uses arbitrary pair tables. The structured comparator uses a scalar contribution when the paired labels match. The CPU reference checks FP16-representable pair energies, Boltzmann conditionals, CDF selection and full energy of decoded states. For each K, a fixed-seed four-site fixture produced 23 passing records among 24 checked, all copies of one qualifying state. These fixture counts are a correctness check. The full-size workloads assume a 2% terminal hit probability for an independent 128-sweep digital start and use 342 starts per routed task. The sensitivity grid varies hit probability from 0.002 to 0.2 and charges the corresponding restart budget in each row.

For an update the GPU model reads K FP16 entries from each active neighbor column and the unary vector, accumulates energies, computes K exponentials and the partition sum, generates a uniform variate and selects through a work-efficient CDF scan. The equality-only kernel loads one scalar pair weight per neighbor and adds it at the neighbor label. Both kernel models price all K exponentials and the CDF, cold input staging or optional residency, local state traffic, color synchronization, terminal scoring/reduction and independent host verification. The cold dense kernel also prices preparation of an axis-transposed copy. Rates of 1.6 TB/s effective HBM, 10 TB/s effective cache, 20 T scalar operations/s and 0.8 T exponentials/s are assumptions. Both GPU baselines use USD 3/h and 850 W at the wall as modeling inputs. NVIDIA publishes 3.35 TB/s peak HBM bandwidth and 700 W maximum device TDP for H100 SXM. [NVIDIA H100 specs](https://www.nvidia.com/en-us/data-center/h100/#specifications) · [CUDA programming guide](https://docs.nvidia.com/cuda/cuda-programming-guide/index.html)

Ideal equilibrium occupied-state probabilities are proportional to dose times exp(-free energy/RT). Equimolar doses reproduce the digital conditional if pair-dependent free energies realize the Hamiltonian and the update semantics preserve its stationary law. A fixed total dose makes the dose per label fall by four from K=64 to K=256. Equal-affinity total occupancy stays 0.909 for both. The default simultaneous-occupancy factor is 0.909^64, about 0.00224, and the designated-label encounter completion falls from 0.755 to 0.296. The retained-label sensitivity removes the simultaneous vacancy penalty. Reliable label retention, mutually exclusive binding and independently programmable dense pair controls are physical requirements. For the dense model, chemical fabrication and calibration price O(NK + edges K²) controls. The equality model uses one pair control per edge as a favorable assumption. The free-pair sensitivity assumes the dense Hamiltonian is unchanged and those controls add zero cost. Its GPU ledger is identical to the corresponding priced dense row.

## Accounting and provenance

For a candidate with prefilter probability p, the enrichment model weights a true pass by 0.70 p and a leaked decoy by epsilon_FP times (1-p). Assuming sufficient survivors for each routed objective and unbiased readout, their normalized share gives read precision q. The per-attempt expected delivery of one distinct verified state is (1-p_batch) times (1-(1-q)^reads). This is optimistic if copied candidates correlate, allocation is uneven or routes run out of survivors. The batch retry scenario is 5%; the read misses are folded into the same final retry probability. All read/check costs are unconditional per paid attempt. The output also reports the attempt budget for a common 0.001 residual miss target under independent retries. Correlated batch failures can invalidate that projection.

Chemical prices and wall-plug budgets are modeling inputs, including fixed 25 USD calibration, 35 USD enrichment, 25 USD readout overhead, an effective USD 250 per billion reads, fabrication scaled by control count, 150 W during annealing, and energy allowances for the other stages. The 1e6 default routable objectives and the 1e9 digital read ceiling are capacity assumptions. Distinct routing, selected survivor supply, per-stage costs, power, leakage, independence, absolute hit probabilities and usable scaffold cycles require evidence on the same workload. The model treats the requested Ligase/ExoV leakage as a final false-positive probability over 1e-6 to 1e-4. Its energy ledger prices operating wall-plug energy and allocates fabrication energy once over reuse.

Each row embeds a `canonical_payload` for [6C's scorer](scorer.py). The canonical IDs label modeled one-state delivery contracts on the full-size rows. The separate tiny replay reports actual verified state IDs. The scorer divides unconditionally paid costs by the expected unique deliverable after retry. GPU and CPU models are developed against the same energy acceptance and attempt contract for each row. These results qualify modeling arithmetic and CPU reference correctness. Physical costs and GPU performance remain unmeasured in this audit.

## Replay on Orin

Run from Gamma. Use an available CPU from the process affinity list if CPU 0 is unavailable.

```bash
taskset -c 0 python3 -B -m unittest \
  projects.chemical_inference.full_ledger.test_track1_scaling \
  projects.chemical_inference.full_ledger.test_track2_potts
taskset -c 0 python3 -B -m projects.chemical_inference.full_ledger.track1_scaling \
  --sweep --capacity-sweep
taskset -c 0 python3 -B -m projects.chemical_inference.full_ledger.track2_potts --sweep
sha256sum projects/chemical_inference/full_ledger/{track1_scaling.py,test_track1_scaling.py,track2_potts.py,test_track2_potts.py,track12_notes.md}
```
