# Triangle 6 Round 2, seat 6A

Round 2 follows the owner’s revised any-axis goal on Gamma `5e32eb81`. The owner’s continuation and scope were verified in the Antigravity source transcript. The project’s [canonical gates](../GOALS.md#gates) separate inference fidelity from scaled advantage. The results below establish computational behavior and identify parameters worth measuring.

## Gate A on learned weights

The workload samples a completion of a fixed 2×3 or 2×4 hole in an 8×16 document-occupancy layout. All 64 or 256 completions form the codebook. A task output passes when it reconstructs the held-out source crop within one incorrect hidden cell. The reference digitally evaluates the existing Gamma patch potential and samples a centered FP16 softmax. Six cases are public development examples from JavaScript and Markdown source files excluded from training. The two deterministic selections per file are the first and middle crop. The task measures layout completion on those files. Its results have no statistical scope beyond this development set.

The head reuses [Gamma’s layout model](../autonomous/layout_model.py) and [training split](../autonomous/layout_cases.py). It fits 16 smoothed log-patch weights on 456 crops from five Python files. The exact weights are the integer vector `(-1228199, -4130817, -3989956, -2198471, -3964688, -4368463, -5449510, -3904060, -3965649, -5457454, -5312464, -3707909, -2166880, -3811312, -3728403, -1625688)` at scale (2^{20}). Their SHA-256 is `3996759b47917f6a29819bc2ae538251c8782889bbf24298a9ff64e61360f565`. The training crop input SHA-256 is `017f8c39bd91d8af993cec4cb4d8399842ed57225f5c9ee95f22350a13cc23ac`. The simulator output pins individual source hashes and the evaluated codebook. An independent test checks every sampled local score difference against the existing full-layout model. A software compiler supplies the per-codeword patch counts. A complete device would have to price and validate how those features reach the array.

### Shared bath and optical path

The simulation programs overpotentials using the thermal scale of 25.7 mV and forward transfer coefficients of 0.5 or 1.0, giving 51.4 or 25.7 mV per log unit. It evolves a first-order driver, shared double-layer charge, forward and reverse Butler–Volmer flux, local surface species, and bulk depletion and recovery. Mass transfer fades with a regularized inverse square root of active-pulse time, a reduced-order approximation to Cottrell scaling. It is not a spatial diffusion solver. The implicit integrator closes the shared-node current, including the capacitive term, and enforces bounded concentration by its update equations. One warm-up pulse with 50% duty precedes the priced active pulse. A lot draws a 2 mV rms fixed offset per electrode. Circuit, inventory, detector gain, and kinetic constants are modeled inputs. [IUPAC Cottrell equation](https://goldbook.iupac.org/terms/view/09069) · [Electroanalytical Butler–Volmer equation](https://doc.comsol.com/6.4/doc/com.comsol.help.battery/battery_ug_electrochem.07.155.html)

The differential optical model encodes signed weights in two nonnegative Beer–Lambert transmissions with an assumed calibrated linear subtraction stage. Optical depth proportional to weight is a separate nonlinear ablation. In a constant-surface, fast-driver limit, the normalized forward event intensities exactly recover the softmax because the shared bath voltage multiplies every forward branch by the same factor. Local depletion breaks that cancellation. The Poisson detection model assumes a directional ECL observer, with a modeled yield of 2e-7 detected events per forward electron. A signed net current is a different measurement. Every default row has at least one negative net branch. The ideal analog comparator has the same normalized exponential law without electrochemical diffusion. A fabricated CMOS network has demonstrated tunable soft-max behavior on 20 channels, so shared-node normalization alone is insufficient evidence for a chemistry advantage. [Silicon soft-max circuit](https://proceedings.neurips.cc/paper_files/paper/1999/file/3e7e0224018ab3cf51abb96464d518cd-Paper.pdf)

### Measured simulation outputs

The default sweep ran 288 rows across two label widths, two transfer coefficients, two offset seeds, six input cases and the six probe frequencies. Zero rows met the diagnostic joint thresholds of TV ≤0.05 and KL ≤0.05 nats against the FP16 target. Fifty rows also exceeded the assumed 0.8 V cell compliance. The table reports medians of the simulated conditional divergence and the probability of detecting at least one event per paid active pulse.

| K | Frequency | TV | KL, nats | Detection probability | Layout pass per paid pulse |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 1 kHz | 0.896 | 2.57 | 1.00 | 0.140 |
| 64 | 20 kHz | 0.655 | 1.00 | 0.900 | 0.239 |
| 64 | 250 kHz | 0.136 | 0.099 | 0.046 | 0.00784 |
| 64 | 500 kHz | 0.275 | 0.299 | 0.00369 | 0.000738 |
| 256 | 1 kHz | 0.933 | 2.77 | 1.00 | 0.106 |
| 256 | 20 kHz | 0.857 | 1.94 | 0.996 | 0.124 |
| 256 | 250 kHz | 0.271 | 0.242 | 0.207 | 0.00995 |
| 256 | 500 kHz | 0.342 | 0.391 | 0.0210 | 0.00112 |

Digital median layout pass probabilities are 0.330 at K=64 and 0.00147 at K=256 on the selected examples. The modeled output can have higher task pass on some mixed crops while drawing from a materially different distribution. The sweep keeps both measurements. Empty pulses count as failures in task pass per pulse. The Poissonized bulk histogram diagnostic charges all pulses, reports zero bins explicitly, and reports KL as unavailable when observed support is missing.

The paired follow-up holds one case and lot fixed for each K at 1, 20, and 500 kHz. It refines the integration from 20 to 80 steps and independently changes the assumed driver time from 2 µs to 0.1 µs and surface inventory from 0.2 pC to 20 pC. These are unpriced circuit and inventory sensitivities. The tighter integration shifts TV by less than 0.01 in the six baseline pairs and leaves their fidelity failure intact. Faster drive alone clears zero of six profiles and 100× inventory alone clears four of six. The combined sensitivity clears all six on conditional TV and KL, but the K=256 results at 20 kHz and 500 kHz exceed the assumed voltage compliance. The K=64 case at 500 kHz detects an event on 0.668 of paid pulses. The improvement requires directional forward-event observation and holds the bulk-to-surface ratio fixed as both inventories scale.

## One boundary read for a distribution

The matched observable is the complete histogram of total magnetization (M=2\operatorname{popcount}(z)-N). It is one downstream deliverable with explicit bins and an error budget. Existing direct enumeration and the independent oracle agree on the four public cases to within (8.4\times10^{-17}). The modeled equilibrium scaffold’s marginal is propagated through 1% adjacent-bin confusion. Its nominal TV is 0.00219 to 0.00481 and KL is (8.32\times10^{-5}) to (4.84\times10^{-4}) nats after fixed pseudocount smoothing. These four nominal cases omit binding-energy disorder. 6C’s separate calibration challenge found that disorder and calibration uncertainty can dominate this nominal error.

For TV ≤0.05 and KL ≤0.05 nats at joint confidence at least 95%, the sufficient iid event counts are 23,099 to 132,031. The calculation uses a subset concentration bound for TV and simultaneous one-sided bin floors for KL. The reported 1.3× event allowance for parent correlation is a scenario. It does not extend the iid confidence guarantee to correlated events. The aggregate read assumes independently populated, separately routed bins and one crossing to RAM. The GPU sampling comparator builds a digital alias table and accumulates the required iid draws on device before returning the same histogram. Direct digital enumeration avoids sample error and is cheaper on the small public cases. The modeled chemical energy advantage versus direct GPU enumeration lies between 0.043 and 0.169. Both wall costs and the per-batch capacity are assumed. Readout charges a fixed crossing, a per-bin cost, and the operating stages needed to create the distribution.

A 256-bin acquisition at 16 bits/bin carries 512× the payload bits of one 8-bit token ID. The legacy price comparison needs 165 independently verified answer-equivalents per acquisition. One qualified histogram supplies one histogram. The representative redox codebook acquisition fails the TV/KL budget before counting noise, so the report withholds comparable matched pricing for those rows. Earlier marginal measurements remain a different deliverable from a verified Potts optimizer answer.

## N=128–512 conditional crossover

The adapter reads [6B’s Orin Potts measurement code](gpu_potts_measure.py) and its 48 JSONL cells. The raw evidence SHA-256 is `f5e98ac67b83fbe46a611fafa6848cf6bc5dcef80c349de4fd5dac1d0199e8a5`. N=96 and N=128 contain three seeds each, 1,024 starts per cell, and CPU-verification timing for a planted zero-energy target. Fits keep K, pair family, temperature, sweeps and replica count fixed. They price full end-to-end elapsed seconds per observed paid start and project both power-law odds and exponential odds for successful restarts. The fitted odds use a finite smoothing prior for zero and complete hit counts. Tape-out, physical routes, holding energy and wall-plug power remain unmeasured. Digital price of USD 0.60/hour and 40 W at the wall are scenario inputs. 6B’s module rails have a different energy boundary.

There are eight fit groups and 160 modeled rows at N={128,192,256,384,512}. No default chemical row reaches the 10× screen versus the fitted Gibbs or tempering comparator. Sixty-six favorable rows cross on at least one axis against those samplers. As an example, the high-capacity dense K=256 tempering fit first crosses 10× at N=256 with exponential odds and N=384 with power-law odds. The divergence between those fits reflects two measured sizes and sensitivity to a low measured restart hit rate. Larger N values have no measured hit-rate guarantee. The cheap direct algorithm for each planted fixture scans the unique zero of each unary row and independently verifies its zero total energy. All tested rows stay below 0.028× on either axis versus a CPU pricing scenario for that exact alternative. The bypass was also executed on three fixtures and matched their verified targets. None of the crossover screens constitutes a qualified Gate B result.

In 6B’s separate signed/frustrated GPU control all 48 cells hit the chosen attainable threshold on every start. Those cases have different objectives and acceptance thresholds. The signed records therefore provide a target-sensitivity check and remain outside the planted zero-energy fit.

## Replay

Run these commands from Gamma. `GRID` must point to 6B’s SHA-pinned raw JSONL. The optional `--bypass-replay` adds nondeterministic host timing. All other printed measurements are deterministic model replay.

```bash
taskset -c 0 python3 -B -m unittest \
  projects.chemical_inference.round2.test_gate_a_redox_sim \
  projects.chemical_inference.round2.test_bulk_readout_crossover
taskset -c 0 python3 -B -m projects.chemical_inference.round2.gate_a_redox_sim
taskset -c 0 python3 -B -m projects.chemical_inference.round2.gate_a_redox_sim --followup
taskset -c 0 python3 -B -m projects.chemical_inference.round2.bulk_readout_crossover \
  --gpu-measurements "$GRID"
sha256sum projects/chemical_inference/round2/{gate_a_redox_sim.py,test_gate_a_redox_sim.py,bulk_readout_crossover.py,test_bulk_readout_crossover.py,track_a_notes.md}
```
