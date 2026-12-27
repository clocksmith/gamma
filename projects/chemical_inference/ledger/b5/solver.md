# B5 digital Ising solver

The frozen [solver](solver.cpp) supplies a digital control for the stronger
solver question in [G3](../../G3.md#what-decides-pooled-ising-search-from-48-spins-up).
All checks and timings recorded here are development evidence from Orin.
Seat C owns recovery measurements on the B1 suite.

## Frozen implementation

Source SHA-256
`0b0d0ed40fb4099116c49035e94dcff5a11a92cc4982691d75110e109d00c2cd`.
Build with `g++ -std=c++17 -O3`.

The input stream contains `n m`, `n` signed field integers, `m` triples of
zero-based endpoints and a signed coupling integer, then zero or more unsigned
64-bit decimal seeds. Whitespace separates all tokens. Emit a line of `n`
literal `+1` or `-1` tokens for each seed and flush it before reading the next
seed. End the batch at EOF.

Generate the B1 inputs with [`exact_ising.instance`](../b1/exact_ising.py).
Convert each returned field and coupling with `round(1000 * value)`, as B1
does. The solver maximizes the integer log weight
`sum(h[i]*s[i]) + sum(J[i,j]*s[i]*s[j])`, equivalently minimizing the B1
energy. It compares integer scores and keeps the first state at a tied best
score. The caller can independently rescore every returned state.

Each seed starts one SplitMix64 stream and one random spin state. Run 32
geometrically spaced temperatures from 3.5 to 0.07 times the mean absolute
coupling, with 16 sweeps of `n` random single-spin proposals at each
temperature. Accept losing moves with the Metropolis probability. Reconstruct
the best state seen, then run 16 passes of `n` single-spin and `m` coupled-pair
proposals, accepting only strict improvements. A four-regular B1 graph has
`m = 2*n`, so the budget is exactly `560*n` proposals per seed.

| Spins | Annealing proposals | Polish proposals | Total |
| ---: | ---: | ---: | ---: |
| 48 | 24,576 | 2,304 | 26,880 |
| 64 | 32,768 | 3,072 | 35,840 |
| 96 | 49,152 | 4,608 | 53,760 |

A repeated seed produces the same result within the same build whether issued
alone or in any position in a batch. The proposal count is fixed. Accepted
flips and score updates vary by trajectory, so charge measured execution
time for the complete call.

## Development checks and cost

Run the [stdlib tests](test_solver.py) and optional timings from Gamma's root.
The runner compiles in a temporary directory outside Gamma and removes it on exit.

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= \
  "$HOME/.local/share/uv/python/cpython-3.12-linux-aarch64-gnu/bin/python3.12" \
  -B projects/chemical_inference/ledger/b5/test_solver.py --timing
```

Six checks passed with GCC 11.4.0 on aarch64 and Python 3.12.13. The independent
Python scorer fully enumerated six synthetic frustrated graphs of 8 or 10 spins
and verified 72 returned states against their exact optimum. Other checks covered
signed input, seed boundaries, subprocess repeatability, batch order and
duplicates, streaming output before EOF, and malformed input. A temporary
challenge build with strict warnings and UBSan also matched 10,000 single and
pair gain calculations and 10,000 state updates to full integer rescoring on a
separate synthetic four-regular graph.

The test runner derives synthetic graph and restart seeds from the first
64 bits of SHA-256 under `B5/A/development/v1/`. The file-format checks also
use explicit seed boundary values. The development suite uses relabeled
circulant graphs with B1-scale coefficient magnitudes. The timing below is
one observation per size and process arrangement. It includes synthetic
input construction, serialization, subprocess launch, graph parsing and setup,
all solver scoring and restarts, spin output, output parsing, and independent
rescoring. CPU sums parent and child user and system time. The build occurs
before the timed calls.

| Spins | Batch CPU, 256 seeds (s) | Batch wall (s) | Batch CPU per seed (ms) | Cold CPU per seed, 16 single-seed processes (ms) | Cold total wall (s) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 48 | 0.121009 | 0.119125 | 0.473 | 4.359 | 0.067875 |
| 64 | 0.138255 | 0.136449 | 0.540 | 4.440 | 0.068848 |
| 96 | 0.225893 | 0.224375 | 0.882 | 5.151 | 0.082564 |

## Matched recovery cost

Use separate independent starts per B1 instance. Count a hit only when
independent integer scoring matches the exact B1 optimum. For simultaneous 95%
coverage across a prespecified family of `q` cases, use a one-sided exact
binomial lower bound `p_L` at `alpha = 0.05/q` on each case's success
probability. Report the family and per-case counts. For an all-hit row with
`N` starts, `p_L = alpha^(1/N)`, which is below 1. For `0 < p_L < 1`,
`ceil(log(0.001) / log1p(-p_L))` fresh independent starts limit the miss
probability to 0.001 at the stated confidence. A zero lower bound gives
no finite measured restart budget.

For a 0.001 bound on any miss across a set of instances, allocate per-case
miss budgets that sum to 0.001. Use those budgets in the restart formula
alongside the confidence allocation above. For example, 256 hits in 256
trials give `p_L = 0.977966` with 15-case simultaneous 95% coverage.
That row takes two restarts at a 0.001 per-case miss budget or three
at a budget of 0.0002 for each of five cases.

Run the prescribed restart batch, rescore its outputs and select the highest
score. Charge setup, process launch, input, search, output and independent
scoring to the resulting answer. Report which setup was amortized. A solver
timing and recovery bound describe a digital control under this fixed B1
family and seed protocol. They provide no physical or gate evidence.
