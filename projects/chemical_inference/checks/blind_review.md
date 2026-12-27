# Seat 6B: blind review of protocol draft 2

**Lead result:** the Model A and Model F mathematics holds up. The text is not ready to freeze: one holdout requirement cannot be met, one gate condition cannot be met as `tau` is defined, and several rules that decide a gate are missing.

Work `tri6-protocol-20261226-b`, seat `tri-6b-opus-high-1`, 2026-12-27 UTC. This is development review. It makes no gate claim, and no holdout case was written.

Line numbers refer to `PROTOCOL.md`, SHA-256 `c29362f43dc1437b20cf2acfeb322e3f43814995c782dd0126fbc90cc6fbe9d9`.

## Must be settled before a freeze

1. **No legal case for depletion with repeated digestion (lines 151, 172).** Line 151 requires `digestions = 1` for depletion. Line 172 requires a holdout case for each operator and each kind of pass, including repeated digestion. Suggested fix: ask for each *legal* pair, which is five.

2. **"Samples at least three `tau` apart" cannot be shown from the run itself (lines 142, 231).** `tau = 1 + 2 * sum of autocorrelations` is counted in samples. For non-negative autocorrelations it is at least 1, so `tau` in time is at least the sample spacing, and the spacing can never be three times it. `tau` has to come from a separate run with fine spacing. The text names no such run, no spacing for it, no rule for where to cut the sum, and no result field. Without them the scorer cannot check G1.3.
   The 0.25 percent figure is right for a finely sampled single mode: `tau` is then twice the relaxation time, and `exp(-6)` is 0.0025.

3. **Model F has two authorities (lines 7, 146, 243).** Line 7 says this file is the whole contract. Line 146 says `ledger/funnel.py` holds the closed forms and "they are the reference". Line 243 says 6B must not read that code. If the prose and the code differ, 6B cannot know which one binds. Suggested fix: make the prose the reference and the code an implementation of it.

4. **A capped tolerance can produce a false failure (lines 141, 196, 235-238).** The tolerance is the largest *grid* value that passes, so the example grid cannot report more than 0.4 kcal/mol. If the low end of the ledger's range is above the grid's top, a design that passes everywhere is still reported as "fails uncalibrated". The grid is also coarse near that comparison. Require the grid to reach past the low end, and mark a tolerance at the grid's top as "at least".

5. **The noise tolerance is not a binding-energy tolerance alone (lines 125, 141).** P1 stays on during the sweep, so dosing error uses part of the allowance. In my synthetic 16-spin instance with 32 edges, dosing error alone at `dose_sigma = 0.05` gave a 95th-percentile total variation of 0.096 against the limit of 0.10. "Zero means below the grid's first value" would then be wrong: the design could fail at `sigma = 0`. Report the measures at `sigma = 0` too, or fix the `dose_sigma` for gated cases.

6. **The G1.3 controls may lack power (lines 170, 231).** The test must reject altered laws, but cases have a maximum sample count and no minimum, and no lower limit on a non-zero field. Expected chi-square excess (noncentrality) for one edge:

   | Control | Setting | Noncentrality |
   | --- | --- | --- |
   | Couplings times 1.2, `J = 0.4`, fields 0.2 | 20,000 samples | 106 |
   | same | 2,000 samples | 11 |
   | same | 500 samples | 2.7 |
   | Fields flipped, `J = 0.5`, 20,000 samples | fields 0.02 | 34 |
   | same | fields 0.01 | 8.6 |
   | same | fields 0.005 | 2.2 |

   At `p < 0.001` a value near 10 is often missed. A correct simulator could then fail G1 because of the case. Set minimums, or compute the power of each case before the freeze.

## Missing rules that can change a result

7. **Pooling (line 231).** "Pooled to an expected count of five" does not say which states merge or in what order. Different choices give different `p` values. Fix the order before the scorer runs.
8. **`found` does not limit the miss probability to `miss_probability` (lines 153, 161).** It requires two expectations to reach `L`: surviving molecules and reads. Each stage alone can miss with probability up to about `delta`, so together they can miss up to about `2 delta`. The realised share among survivors also varies. Call it a criterion on expected values, or use `ln(2/delta)` for both.
9. **The search budget uses an undefined enrichment (lines 152-153).** Odds enrichment is defined against all *other* classes; line 153 uses it "against the whole pool". With the line 152 definition, exact odds need `2^-b / (1 - 2^-b)`, not `2^-b`. The read condition then equals F5's `R * share >= L` exactly. As written the two differ by a relative `2^-b`. No result field uses this budget.
10. **Draw counts for `n` = 11 to 15 (line 168)** are not given, though 6B may choose a graph of that size.
11. **Deceptive and gated can overlap (lines 168-169).** Deceptive cases are "reported, not gated", but one could meet every gated condition. Say which label wins.
12. **Zero-over-zero in F1 and F2 (lines 157-158).** If nothing survives, the enrichment is undefined. State the claims for a decoy with non-zero survival.
13. **What a seat does with an impossible case** is not stated: a coupling above the ceiling, or no survivors in a readout. My oracle refuses the first, and gives a null share and `found: false` for the second.
14. **Chain size (lines 178, 202).** The chain is required for any case with at most three edges, but `n` is not limited there. Isolated units multiply the state count by about three each. Limit `n` to 6 or less, or require every unit to have an edge.
15. **Result format.** There is no result schema name, and no rule on extra keys. `marginal_max_error` does not say what it is compared with; I compare the chain's spin marginal with `exact_marginal`. An error key such as `"0.05"` depends on how the number is written; I use the JSON spelling Python gives it, so `1` and `1.0` differ.

## Smaller points

16. **Relative `1e-9` in G2 needs care (line 243).** Plain `1 - exp(-x)` has a relative error of about `1e-11` at `x = 1e-6` and `1e-9` at `x = 1e-8`. Powers from sites and re-challenges multiply it. All sides should use `expm1`, or the holdout should keep `a / D` above about `1e-6`.
17. **Discrete outputs at a threshold (lines 130, 139, 141, 161).** The count out of reach, the most probable state, the tolerances and `found` can flip on the last digit. State how the scorer treats a disagreement when the number behind it agrees to `1e-9`. Ties for the most probable state also have no rule.
18. **Foreign load counts a pocket's own arms (line 38).** The rule says arms bind pockets that are "not their own", but `c` uses the bath's whole arm load, own arms included. For one edge the overcount can reach a quarter of `c`; it shrinks as `1 / |E|`. Also, P1 can push real arm load above `4 |E|`, which filler cannot correct. Both are acceptable as assumptions; line 116 should list them.
19. **Room for cross-talk in gated cases (lines 83, 168).** With `K2 = 100`, `|J| = 1.2` needs `c <= 1.158`. That is a `crosstalk` of at most 0.0193 on 15 edges and 0.0090 on 32. This is a limit to know, not a contradiction.
20. **F3's wording (line 159).** "Does not multiply" is right for decoys that sealed. Total enrichment does still rise with each digestion, from the leak-limited value to the ratio of closure probabilities.
21. **K3,3 cannot be a gated case (lines 167-168)**, because it has 6 units and gating needs 10. The six gated cases must come from the Petersen graph, the cube and 6B's own graph.

## Claims checked

"Derived" means I worked it out from the definitions. "Tested" means a separate calculation in `test_oracle.py` agrees.

| Claim | Finding |
| --- | --- |
| A1 marginal | Derived. Tested against direct sums with random loads and factors, to `1e-14` |
| A2 effective objective | Derived. Tested with edges listed in both directions |
| A3 compiler and ceiling | Derived: the dose is the smaller root of `eta (1 + c + x)^2 = K2 x`. Tested with and without cross-talk |
| A4 dynamics | Derived for any factors, given positive rate constants. Detailed balance, global balance and one class tested on small chains |
| A5 slow flips | Derived. The full chain approaches it with an error proportional to `k_flip` |
| F1 | Confirmed when the target is fully matched. It follows because `1 - exp(-x)` is concave, and leaks or extra closure routes only lower the ratio. The bound is approached at small exposure |
| F2 | Confirmed where survival is non-zero. With a finite open discrimination, a counterexample is in the tests |
| F3 | Confirmed, with point 20 |
| F4 | Confirmed for `s > 0` |
| F5 | Implemented exactly for both variants. Tested by listing every match pattern |

Two properties of calibration matter to both seats. On a rail, the single-arm terms factor out:
`4 |J_e| = sum over the two species of ln(1 + K2 x d_i d_j d_c / ((1 + c + x d_i)(1 + c + x d_j)))`.
Each term rises and then falls with `x`, so `J_e` can cross its target more than once. A plain bisection on `(0, 1]` can return the wrong root, or report an edge out of reach when it is not.

## The oracle

`checks/oracle.py` implements all three commands with the Python standard library.

- **Covered:** every result field the protocol assigns to 6B: exact laws, chain, relaxation times, all three kinds of dosing, the sweep, funnel and readout.
- **Not covered:** `stochastic`, `survivors` and `molecules`, which belong to 6A; the scorer's tests; the ledger; G3.
- **Refused with exit status 2 and no output file:** malformed cases, couplings above the ceiling, zero couplings in perturbed or readout cases, `n > 16`, repeated edges, a missing `target` class, and chains above 1.5 million states.
- **Own choices where the text is silent:** points 13 and 15, and the first index on a tie for the most probable state.

| Check on Mercury, one thread, Python 3.15.3 | Result |
| --- | --- |
| Test suite | 33 passed in 1.1 s |
| Deliberate errors planted in the oracle | 17 of 17 caught |
| 10 spins, 15 edges, 2,000 draws, 10-value grid, two calibration errors | 4.8 s |
| 16 spins, 32 edges, 500 draws, same settings | 39 s |
| Chain with three edges on four units and cross-talk, 69,850 states | 0.5 s |

The first test run had four failures. Three were mistakes in the tests: a wrong bound, a wrong example, and a reference with the precision loss in point 16. The fourth showed that no case reached the two-peak calibration branch, so I added cases that do. No failure led to a change in `oracle.py`.

**Limits**

- Python 3.12, the oldest version the protocol allows, was not tried.
- The perturbation test uses the oracle's own root finder. That root finder is tested separately against a scan.
- Relaxation times are tested against known results and small chains, not against a second solver at 10 spins. The precision of a relaxation time falls when the spectral gap is tiny.
- The planted-error and timing scripts were temporary and are not part of the three files.

| File | SHA-256 |
| --- | --- |
| `checks/oracle.py` | `0658f057ae3d1c5c7a2f3904cb58b948433c758099797e33c7f603141fe1e0ef` |
| `checks/test_oracle.py` | `79e302f3ed1919edce05e97b324dd0d744099151f006aa5263a815b9329634f9` |

This file's hash is in the report to 6C.

## What I consulted

- **Scientific input:** `PROTOCOL.md` at the hash above, and nothing else.
- **Instructions:** the task message, the workspace and Gamma instruction files, and bus messages from 6C, which held no scientific content.
- **Not opened:** `sim/`, `cases/`, `score/`, `ledger/`, any earlier file in `checks/`, the README, INTENT, GOALS, reports, history, or another agent's work. I tested for my three file names and did not list the directory.
- **Seen without asking:** my session started with Gamma's five latest commit titles. They concern other projects.
- **Isolation:** by instruction only. I worked in Mercury's shared checkout, not the separate clone that line 18 asks for. 6C should decide whether that affects the round's label.
- **Independence:** model seats can share habits and errors. Agreement between them is weaker evidence than agreement with a derivation.
