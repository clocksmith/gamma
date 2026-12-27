# Write-once population inference audit

Shared-checkout development only. The simulator tests recovery of whole
abstract states from a fixed learned score. The cases and settings are
inspectable development fixtures, and score regret measures fidelity to the
fitted objective. Independent task utility and physical performance remain
unmeasured.

## Matched task and controls

The input is a 24-bit observation and the answer is one complete 24-bit latent
state. The fixed scorer gives two points for an observation match and three
for an equal adjacent pair. These weights come from Laplace-smoothed log odds
on eight separate synthetic labeled training pairs, quantized to integers.
The write copies each input bit to its own site. It performs no search and
contains no candidate. The weights stay fixed across cases.

The autonomous path initializes 16 random founders, advances each for the
first half of the update budget, and branches each into eight descendants.
Each then advances independently using local heat-bath updates. Terminal
selection and one batched read follow. Intermediate states stay internal.
The standard and long runs use 96 and 384 updates per lineage, respectively.
The settings assume inverse temperature 1, 2% update-choice reversal, 75%
independent endpoint survival, selector noise with standard deviation 3
score points, and 1% independent read error per bit. These are simulator
inputs without physical calibration.

Uniform selection samples surviving slots without replacement. Ideal selection
ranks by exact pre-read score. Score-biased selection ranks by exact pre-read
score plus independent Gaussian jitter. This assumes access to an internal
score signal and requires ranking nearly the whole surviving population. The
digital verifier recomputes the full score of each distinct decoded payload
and returns the highest-scoring decoded state. Identical latent states still
consume separate slots, can decode differently, and are charged separately
at the interface. The neutral control sets inverse temperature to zero while
keeping the same generation and selector budgets.

The digital rival uses max-sum dynamic programming with two states per site
and a backtrace. It finds an exact optimum in linear time and independently
rescores the returned state with the same whole-candidate verifier. The
reference optimum labels utility offline. The population readout needs only
the scores of decoded candidates. At zero regret, useful means exact MAP,
including ties. At regret three, exact MAP remains an applicable digital
rival and a digital method specialized for approximation could be faster.

## Replayed output

Each cell uses the same four inputs and 32 paired seeds per input. Counts are
verified useful outputs out of 128 attempts. Operation counts and traffic are
measured in the simulator's abstract ledger.

| Control | Ideal | Random | Biased | Exact digital | Population bits/attempt | Population record crossings/attempt |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Neutral dynamics, 96 updates, cap 4 | 0 | 0 | 0 | 128 | 172 | 8 |
| 96 updates, cap 4 | 84 | 10 | 63 | 128 | 172 | 8 |
| 384 updates, cap 4 | 119 | 30 | 96 | 128 | 172 | 8 |
| 384 updates, cap 1 | 98 | 9 | 59 | 128 | 98 | 5 |
| 384 updates, cap 4, regret at most 3 | 128 | 71 | 125 | 128 | 172 | 8 |

At 384 updates and cap 4, a useful state existed before survival in 125
attempts and after survival in 122. Biased selection included one in 105 and
recovered one after read errors in 96. By input, biased recovery was
29, 14, 21, and 32 out of 32. Uniform selection's exact conditional clean-read
mean was 27.85%. The simulator observed 38 of 128 uniform selections hit before
read errors and 30 after errors. The longer run therefore improves useful
generation and retrieval at the same interface budget. Capture remains
sensitive to selector quality and the input.

In that long run, 128 endpoints averaged 103.90 distinct states. Equality
rates were 1.78% within families and 0.99% between families. The biased
selector spent 90 of 512 records on repeated pre-read states. On average it
ranked 95.75 survivor keys with 373 comparisons, decoded 96 bits, and executed
165.23 verifier terms after caching identical decoded candidates. Generation
used 384 founder bits, 752 founder score terms, 3,072 copied bits, 27,648
local updates, about 161,278 local score terms, and 128 survival checks per
attempt. The digital rival used 140 DP terms, 47 DP comparisons, 23 backtrace
edges, and 47 verifier terms per attempt. These units specify work to price.
They do not assign equal time or energy to different operations.

A record crossing counts the two common service frames, one medium write,
one terminal count header and each read candidate. A batched phase groups the
header and all records, giving four phases for the population and two for
digital. The bit ledger charges a 24-bit request and 25-bit response on both
paths, including a status bit and padding on failure. It adds a 24-bit write,
at least one count-header bit, and 24 bits per read record for the population.
Reads are scheduled with the initial request.

| Path at zero regret | Useful/record crossing | Useful/batched phase | Useful/bit |
| --- | ---: | ---: | ---: |
| Long biased, cap 4 | 0.09375 | 0.18750 | 0.00436 |
| Long biased, cap 1 | 0.09219 | 0.11523 | 0.00470 |
| Exact digital | 0.50000 | 0.50000 | 0.02041 |

The single record buys a small improvement in yield per bit and drops recovery
from 96 to 59 while using the same number of phases. Even a perfect one-read
population uses five record crossings and four phases to return one answer,
compared with two for digital. The traffic result therefore survives
improvements to the trajectory generator and selector under this interface.

## Analytic checks and break-even

For a fixed survivor pool with `m` slots, `u` useful slots, and
`r = min(cap,m)`, uniform clean-read hit probability is
`1 - choose(m-u,r)/choose(m,r)`. This applies to slot counts even when
states repeat. A six-slot pool with two useful slots and two reads has hit
probability 0.6. For `g` independent families of `c` exact copies, each founder
useful with probability `p` and each copy independently surviving with
probability `s`, ideal clean-read hit with a positive cap is
`1 - (1 - p*(1 - (1-s)^c))^g`. Two families of two copies at
`p = s = 0.5` yield 39/64. Four independent initial states with the same
marginals yield 175/256. The tests check both controls by exact enumeration
and compare the digital solver to all candidates for every input up to five
bits. A pre-read oracle is a clean-read ceiling. With noisy decode, an
unqualified pre-read ceiling would be wrong because a flip can rescue a bad
state. Given clean availability indicator `a`, a conservative noisy-read
ceiling is `a + (1-a)*(1-(1-e)^(n*r))`, where `e` is the bit error rate and
`n` the candidate length. The default long-run mean of this loose ceiling is
0.98214 under the simulator assumptions.

For a fixed workload mix, let `p_A` and `p_D` be useful outputs per attempt.
Let average digital attempt cost be `C_D`, and let population cost be
`C_fixed + C_gen` in one unit such as dollars or joules. Include the common
inputs and outputs, write, terminal sensing and selection, read, digital
decoding and verification, setup amortization, and any incurred resources.
Strict population break-even requires
`C_gen < (p_A/p_D)*C_D - C_fixed`. Count failed attempts in both averages.
For guaranteed delivery through per-input independent retries, instead
evaluate each input's `C(x)/p(x)` before averaging across the workload.
Every retry pays the write and read again. For time, use end-to-end
attempt time for serial service or sustained attempts per second at matched
concurrency. Local update counts cannot price parallel latency.

**Falsifier.** If a defensible success upper bound is `p_max` and a measured
non-generation cost floor satisfies `C_fixed >= (p_max/p_D)*C_D`, even free
internal generation cannot beat digital in that unit. The simulated long
biased point would require its entire attempt to cost strictly less than
0.75 of the digital attempt at the recorded MAP yields. Costs in dollars,
energy, and elapsed time are unmeasured. The record and batch floors already
falsify a traffic advantage for this chain even with `p_max = 1`.

**Next decision.** Keep the chain as a control for learned autonomous
generation and terminal enrichment. Retire it as a whole-system advantage
candidate. A successor should use a fixed learned objective whose strongest
digital generator is materially more expensive than verification, with
independently useful outputs and input-dependent difficulty. Require a
plausible terminal yield and an overhead budget against that rival before
spending more effort on trajectory tuning.

## Replay

From the Gamma root, use single-threaded CPU-only Python 3.12.

```bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export CUDA_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES= ROCR_VISIBLE_DEVICES=
population_python="$HOME/.local/share/uv/python/cpython-3.12-linux-aarch64-gnu/bin/python3.12"
"$population_python" -B -m unittest projects.chemical_inference.autonomous.test_population
"$population_python" -B -m projects.chemical_inference.autonomous.population --control neutral
"$population_python" -B -m projects.chemical_inference.autonomous.population
"$population_python" -B -m projects.chemical_inference.autonomous.population --control long
"$population_python" -B -m projects.chemical_inference.autonomous.population --control long --read-cap 1
"$population_python" -B -m projects.chemical_inference.autonomous.population --control long --gap 3
```
