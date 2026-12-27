# Triangle 6B Round 2 challenge

The N=96/128 CUDA campaign replaced a guessed hit rate with observations on explicitly identified workloads. Its rates vary sharply with the objective, cutoff and sampler. The tested 256-die redox schedules clear neither 10× unit even before physical qualification. The broader Gate A bulk and directional-readout leads remain open. This is an experiment report under the [project gates](../GOALS.md#gates).

## Orin Potts measurement

Two campaigns each exercised N=96 and 128, K=64 and 256, seeds 7, 31 and 109, scalar equality and dense pair tables, and Gibbs and four-replica parallel tempering. Each of the 48 sampler cells per campaign had 1,024 starts and 128 sweeps. Temperature was 3 integer energy units, with a 1, 2, 4, 8 temperature ladder for tempering. The CPU independently verified every returned witness. The CUDA kernel detected the first qualifying cold-chain sweep and still charged all 128 sweeps. The JSON records thresholds, inputs and fixture SHA-256s, first-hit sweeps, kernel and paired host times, and restart counts to modeled 0.001 miss probability for each fixed instance. The raw count measures restart success only. Duplicate qualifying states earn no extra delivered-solution credit.

The planted fixture has a unique zero in each unary and nonnegative pair terms. Scanning unary minima and verifying the resulting state solves it exactly. The GPU data therefore measure chosen samplers on that family. Any solution-only comparison must include the unary-scan control. The signed fixture contains a frustrated cycle and a CPU-verified energy cutoff from a fixed six-start, four-sweep independent descent. Every signed start met this relatively permissive cutoff. This supports a thresholded performance control, with stricter held-out cutoffs needed for rare-hit inference. The witness generating each cutoff is reported as reference evidence. The GPU gets the objective and cutoff without the witness.

| N=128, K=256 planted | Hits by fixture seed 7 / 31 / 109 | Pooled hits / starts | Pooled 95% Wilson, descriptive | Median full paid run s per 1,024 | Mean GPU + SoC rail per fixed run |
| --- | --- | --- | --- | ---: | --- |
| Equality Gibbs | 3 / 0 / 6 | 9 / 3,072 | 0.154–0.556% | 0.654 | 14.37–15.97 W |
| Equality tempering | 4 / 2 / 12 | 18 / 3,072 | 0.371–0.924% | 1.634 | 20.05–20.39 W |
| Dense Gibbs | 0 / 0 / 0 | 0 / 3,072 | 0–0.125% | 1.190 | 10.78–11.03 W |
| Dense tempering | 20 / 7 / 5 | 32 / 3,072 | 0.739–1.467% | 1.997 | 25.11–25.15 W |

Fixed-instance intervals are the evidence for restart budgeting. Equality Gibbs seed 31 had zero hits and a fixed-instance interval of 0–0.374%. Its evidence supplies no finite reliability restart count. Dense tempering seed 7 had 20/1,024, a fixed-case interval of 1.27–3.00% and a point-estimate 351 starts at 0.001 miss. Those forecasts assume fresh independent starts. The pooled intervals describe the three chosen cases. They do not estimate a distribution over unseen graphs. Wilson endpoints were corrected after the first run to exactly zero for zero hits and one for all hits. Frozen raw files retain their original fields, and the independent replay applies the corrected endpoints.

CUDA 12.6 ran an `sm_87` kernel on Orin. GPU leases were held only for the two bounded runs and released after each. Wall timing includes allocations, transfers, kernel, output, and CPU checking for the batch defined in the log. Signed cutoff preparation is reported separately and includes objective construction. Tegrastats recorded module rails at 100 ms intervals. GPU + SoC values include SoC work, and carrier and PSU losses require an external meter. Smoke batches were shorter than the meter window. [NVIDIA Jetson power rail documentation](https://docs.nvidia.com/jetson/archives/r36.4.4/DeveloperGuide/SD/PlatformPowerAndPerformance/JetsonOrinNanoSeriesJetsonOrinNxSeriesAndJetsonAgxOrinSeries.html).

## Three hardware changes tested together

The bank model prices a 5 fJ dynamic latch decision plus charge integration and reset, DAC, routing and logit work. It includes a 100 mW per-die phase cap, 10⁹–10¹¹ physical cycles, a 256-die bank, a 40 W nominal host, calibration, wall conversion and output. Every die and board term is modeled. A latch with zero static power still places noise, kickback and loading conditions on its input. The 5 fJ number is a sensitivity, and the current-to-charge interface gains no evidence from the latch's rating. [Razavi, StrongARM latch](https://ieeexplore.ieee.org/document/7130773/), [Bindra et al., comparator measurements](https://research.utwente.nl/files/18493418/ESSCIRC_2017_H.S._Bindra_A_30_fj_comparison_dynamic_bias_comparator.pdf).

At N=128, K=256, the proposed 10¹¹-cycle configuration gives 5.89× J and 0.00986× USD with $100 and 1 kJ prep per die. Free prep gives 5.916× J and 4.084× USD, or 8.491× USD at the alternate 185 W per USD/h GPU price. With active and idle intervals fully charged, the loaded board gives 0.644 W per USD/h at this point. Free prep gives 265.5 W per USD/h at the same modeled workload. Within each arm, joules and dollars refer to the same paid attempt. Dividing the two advantage ratios cancels the delivery terms, so `eta_USD / eta_J` equals the ratio of the systems' W per USD/h. The identity applies to fully loaded marginals with the same energy boundary. It does not exempt fabrication.

One byte per raw conversion for 4,096 cavities each on 256 dies at 180 kHz is 188.744 GB/s. Simultaneous per-die phase caps allocate 25.6 W to the chips before the 40 W host and conversion losses. The favorable bank keeps logits and categorical reduction local, then returns only candidate states for final verification. Streaming logits at 16 GB/s drives the N128/K256 modeled wall-energy ratio down to 1.116×. With a 2 fF receive node the simple kTC term is about 18 electrons RMS. For 50 nm and 100 molecules, 20% contrast, illustrative offsets and drift, a single frame misses the per-array Gaussian error budget. Minimum frames in that sensitivity are 19, 21 and 24 for K=64, 256 and 1,024. Frames treat integrated charge statistics and repeated acquisition optimistically. Aging from a per-cycle hazard of 10⁻⁹ caps 90%-inventory reuse near 1.05e8 cycles. A 10¹¹-cycle 90% inventory target requires irreversible loss at or below 1.05e−12 per cycle. The modeled package lifetime, chip noise, yield after calibration and directional readout remain unverified. [Mathwig and Lemay, nanogap mass transport](https://doi.org/10.1016/j.electacta.2013.05.142).

The 77-point size grid crosses N=64–1,024 and K=16/32/64/128/256/512/1,024 for each of seven hardware scenarios. The implementation also solves the first integer N analytically at each tested K. In each modulo-eight lane of N, byte packing, drive terms and times are affine. Cost ratios are linear fractional, so their supremum is at the smallest N for the residue or at the asymptotic limit. The calculation finds no crossover at any positive integer N for these K and scenarios under either GPU hourly price. Free fab gives the highest all-N ceiling of 6.081× J and 8.748× USD across the two GPU cost schedules. Sizing a 24-frame receiver gives an all-N energy ceiling of 1.484× and an N≥64 grid maximum of 0.571×. These are bounds within the specified architectures and assumptions. They do not establish a bound for every physical implementation.

## Independent Gate A and bulk-output challenge

6A's five source and test files and three result JSONs were SHA-256 checked. All 16 upstream tests passed in the isolated pinned-source snapshot and three fresh CLI outputs matched byte-for-byte. Independent scoring recomputed the TV and KL of all 288 default and 30 follow-up forward distributions from raw bin weights. The defaults have no rows beneath both 0.05 thresholds, 50 voltage violations and negative net branches in all 288. Ten follow-up rows clear conditional fidelity; eight also satisfy the model's voltage bound. All 30 have negative net branches. In the 20 kHz K=256 high-inventory scenario, 22.41 pC of forward charge and 17.16 pC reconstructed reverse charge imply about 39.7× directional detection efficiency to suffice at the 0.02-nat KL target under worst-case contaminant labels. The variant with the faster driver produces 0.811 V against a 0.8 V limit. In that variant, going from zero to one warmup pulse changes integrated net charge from 26.55 to 4.65 pC. Four and eight pulses agree to within 0.02% on net charge, while 234 signed channels remain negative. Forward event counting needs explicit direction selectivity and a defined pulse history as well as sufficient photon or charge detection. A current-normalized analog-silicon circuit provides a direct softmax comparator when that is the task. The project's bulk magnetization experiment additionally needs an analog or digital histogram comparator. [Controllable current-mode softmax circuit](https://papers.neurips.cc/paper/1725-a-winner-take-all-circuit-with-controllable-soft-max-property.pdf).

In a finite 50 nm cavity, the ideal planar Cottrell integral would exhaust one pass of the local inventory after 2.805 µs for D=7e−10 m²/s. A 30 kHz half-duty pulse implies 2.44 inventory equivalents. A longer trace requires substantiated replenishment or regeneration. In a shared bath this requires its own geometry and return-path constraints. At a 2 µs driver time constant, the 180 kHz half-pulse reaches 75.1% of the drive step at the end and averages only 46.0% during acquisition. The ideal shared-bias softmax cancels common drive only for matched branch slopes. An illustrative 8-nat ramp with alternating 2 mV offsets and transfer coefficients 0.475/0.525 yields 0.050–0.096 TV across the tested bath potentials. The higher-inventory sensitivity uses 20 pC of one-electron charge equivalents per branch, about 1.25e8 molecules, 100× its base inventory parameter.

A bulk mean magnetization and even its second moment cannot certify the histogram. Two example distributions over bins −2 to 2 match both moments with TV 1. A detector must expose enough independent bin information for the requested output. 6A's four simulated histograms reproduce the reported forward bias and need 23,099–132,031 iid events under the joint TV/KL guarantee. With clusters of 64 and within-cluster correlation 0.05, 10,000 detected observations provide about 2,410 independent observations by the variance diagnostic. This does not itself certify a correlated concentration bound. Bin spill and binding spread need independent calibration and leave less margin for counting noise.

I independently recounted 160 size extrapolations. Sixty-six favorable rows clear the arithmetic screen against the selected Gibbs or tempering policy, zero default rows clear, and zero clear against the exact unary-scan alternative. Two timed size anchors do not constrain tail curvature. Adding a quadratic log-cost term that vanishes at N=96 and 128 moves the illustrative N=256 forecast between 0.197 and 11.85 s with identical anchors. A frozen held-out N≥160 point, a genuinely harder signed target and an exact or efficient task-specific digital control would distinguish timing extrapolation from laboratory performance.

## Artifacts and replay

The analyses ran on one CPU core. The CUDA replay uses the normal CUDA toolkit and a short GPU lease. The raw data and their contents include no wall-meter results.

| Pre-existing frozen evidence | SHA-256 |
| --- | --- |
| Planted CUDA grid JSONL | `f5e98ac67b83fbe46a611fafa6848cf6bc5dcef80c349de4fd5dac1d0199e8a5` |
| Signed CUDA grid JSONL | `6ac0729081dcfa15700b1a9af2c36f86c1c055ac798dcd5dfa0744955350979e` |
| CUDA kernel source | `28af6092b4c933dc383e6dfb4fac8d594c4f2dc05a5e0c9b45f93c3b671c3d8b` |
| CUDA compiled library used for both runs | `5d300bc8cc70508f154ee7130874205d5c35cb5303f5b11ad012058931a42382` |
| 6A Gate A source | `9eb60d0b4dc6a2813e9f61fdabb7d52ff6d4f4d74fe8d4e37ca33328c9fc712d` |
| 6A bulk and crossover source | `9f76896bb366866a015ffa4210915a4b34e5dd786402e87f63aaec8c7c15aeaa` |
| 6A Gate A output | `6f36375a203c40ff3cb4f7b5060e5a9ddfc4f9a17fe6eb6c096f2b8974585afd` |
| 6A Gate A follow-up output | `3b2d1fc5c498cd0b869571449dd654b5a41348898427252ccd6647723c9d1d10` |
| 6A bulk and crossover output | `f10a46dc63662656b8a9477d2c336a3d91a56fa195b46d6180345e747f1ead9a` |
| 6B exact hardware output, nominal GPU | `d4cec5ea134dafe772ee0a731b2822c539b67b7a975975764f3515b44a555826` |
| 6B exact hardware output, GPU density 185 | `6d92ec1f8b67be38fbe5e32defa604aad4a0c94cb1ed8ed69e64f997e22d9f07` |
| 6B independent challenge JSON | `8ba951e2d13da4e382c1691e3a57f82bed13cff5625f50c736a04be8ece95c32` |

Model and analysis commands from Gamma root

```sh
taskset -c 2 python3 -B -m unittest \
  projects.chemical_inference.round2.test_gpu_potts_measure \
  projects.chemical_inference.round2.test_track3_fixed_hardware \
  projects.chemical_inference.round2.test_challenge_round2
taskset -c 2 python3 -B -m projects.chemical_inference.round2.track3_fixed_hardware --exact
taskset -c 2 python3 -B -m projects.chemical_inference.round2.track3_fixed_hardware --exact --gpu-density-185
taskset -c 2 python3 -B -m projects.chemical_inference.round2.challenge_round2
```

The measured inputs, outputs, pulse-history replay, smoke results and benchmark flags are under `/mnt/storage/scratch/tri6-b-potts.XtFd3P/` on Orin. `challenge_round2.py` verifies any of the table's input hashes using `--gpu-log`, `--gate-a-log`, or `--bulk-log` with path and SHA. To repeat the measurement under an authorized GPU lease, select `--objective planted` or `--objective signed` with `--case-seeds 7 31 109 --starts 1024 --sweeps 128` on [gpu_potts_measure.py](gpu_potts_measure.py). CUDA host timings and rail values naturally vary on repeat. The original planted Python wrapper is archived beside the raw logs. For the 6A generator inputs and exact replay commands see [Track 6A notes](track_a_notes.md).
