# Chemical Inference protocol

[INTENT](INTENT.md) · [GOALS](GOALS.md) · [README](README.md)

**Status: draft 2. Nothing is frozen.** It takes in seat 6A's 24 comments on draft 0, seat 6B's 19 challenges, the rulings that followed, and 6A's five points on draft 1. Thresholds marked *choice* were set after looking at development cases. They are choices, not findings. Seat 6C freezes the text by recording the commit and SHA-256 in the README's freeze record. A change after a freeze is a new freeze.

This file is the whole contract between the seats. It defines two models, the cases, the gates and the file formats. Everything here is a statement about a model. None of it is a statement about a laboratory.

## Seats and isolation

| Seat | Role | Owns |
| --- | --- | --- |
| 6A | Builder. Implements both models as simulators. | `sim/` |
| 6B | Challenger. Writes an independent oracle and the holdout cases from this file alone, checks every ledger source, and looks for the strongest reason a gate cannot pass. | `checks/`, `cases/holdout/` |
| 6C | Direction and scoring. Owns this contract, the ledger, the development cases, the scorer and landing on Gamma `main`. | everything else |

- 6B does not read `sim/`. 6A does not read `checks/` or `cases/holdout/` before its own freeze.
- 6A and 6B work in separate clones and send commits to 6C, who lands them. Nothing of 6A's reaches `main` before 6B's oracle is frozen.
- Isolation is by separate clones and instruction, not by access control. If either seat saw the other's work early, the round is labelled development.

## Model A: equilibrium scaffold

### Objective

A graph with `n` spins `s_i` in `{+1, -1}` and edges `E`. Couplings `J_ij` and fields `h_i` are dimensionless (temperature absorbed).

```
p*(s) = exp( -E(s) ) / Z          E(s) = -( sum_{(i,j) in E} J_ij s_i s_j + sum_i h_i s_i )
```

`G` is the set of ground states: every state whose log weight is within `1e-9` of the maximum. The **gap** is the energy between `G` and the next level. The **blank** is the uniform law, an unprogrammed system.

### Parts

- Unit `i` carries one edge pocket for each edge at `i` and one field pocket. A pocket's identity follows the unit's state: pocket `(i, e, a)` is exposed only while `s_i = a`.
- For each edge `e = (i, j)` and each `a, b` in `{+1, -1}` there is a bridge species `B(e, a, b)`. Its first arm binds pocket `(i, e, a)`. Its second arm binds pocket `(j, e, b)`. Its load `x(e, a, b)` is its binding constant times its concentration, a dimensionless number. The compiler never doses above 1.
- For each unit there are two field ligands `L(i, a)` with loads `y(i, a)`, not capped.
- **Foreign load.** Every arm also binds every edge pocket that is not its own, without bridging, at `crosstalk` times its load. Inert filler arms are taken to hold the bath's total arm load at `4 |E|` for every instance, so each edge pocket carries the same foreign load `c = crosstalk * 4 |E|`, whatever the couplings and whatever a perturbation does. Field pockets carry none. The topology fixes `c`, so the compiler may use it and stay coordinate-local.
- The bath is buffered: loads do not change as molecules bind.
- `K2` is the dimensionless ring-closure constant: the weight of a molecule that holds both pockets of an edge, relative to the same molecule held by one arm.
- A species with zero load is absent. States that hold it are not in the state space. With `c = 0` there are no foreign-arm states.

### Microstate and weight

A microstate is the spins plus, for every edge `e = (i, j)`, one of:

- the `i` side is empty, holds a foreign arm, or holds the first arm of `B(e, s_i, b')` for `b'` in `{+1, -1}`; and independently the `j` side is empty, holds a foreign arm, or holds the second arm of `B(e, a', s_j)` for `a'` in `{+1, -1}`;
- or the edge is bridged: one molecule of `B(e, s_i, s_j)` holds both pockets;

plus, for every unit, a field pocket that is empty or bound.

Each species has side factors `d_i` and `d_j` for its two arms and a closure factor `d_c`. Each field ligand has a factor `d`. All are 1 unless a perturbation sets them. The unnormalised weight is the product of:

```
x(e, s_i, b') d_i(e, s_i, b')                     for each i side held by one arm
x(e, a', s_j) d_j(e, a', s_j)                     for each j side held by one arm
c                                                  for each side held by a foreign arm
K2 x(e, s_i, s_j) d_i d_j d_c   (of that species)  for each bridged edge
y(i, s_i) d(i, s_i)                                for each bound field pocket
```

### Claims to prove

```
X_i(e, a) = sum over b' of x(e, a, b') d_i(e, a, b')        X_j(e, b) = sum over a' of x(e, a', b) d_j(e, a', b)
Z_e(a, b) = (1 + X_i(e, a) + c) (1 + X_j(e, b) + c) + K2 x(e, a, b) d_i d_j d_c
F_i(a)    = 1 + y(i, a) d(i, a)
```

- **A1, marginal.** Summing the weight over everything but the spins gives `p_A(s) = prod_e Z_e(s_i, s_j) * prod_i F_i(s_i) / Z_A`.
- **A2, effective objective.** For any loads and factors, `p_A` is an Ising law with

```
J_e   = 1/4 ln[ Z_e(+,+) Z_e(-,-) / ( Z_e(+,-) Z_e(-,+) ) ]
u_e,i = 1/4 ln[ Z_e(+,+) Z_e(+,-) / ( Z_e(-,+) Z_e(-,-) ) ]
u_e,j = 1/4 ln[ Z_e(+,+) Z_e(-,+) / ( Z_e(+,-) Z_e(-,-) ) ]
h_i   = 1/2 ln[ F_i(+) / F_i(-) ] + sum over edges e at i of u_e,i
```

- **A3, compiler.** With every factor at 1 and the coordinate-local doses below, `p_A = p*` exactly.

```
eta = exp(2 |J|) - 1                     realisable only if eta <= K2 / (2 + c)^2     (dose cap of 1)
x   = 2 eta (1 + c)^2 / ( (K2 - 2 eta (1 + c)) + sqrt( K2 (K2 - 4 eta (1 + c)) ) )
J > 0:  x(e,+,+) = x(e,-,-) = x, the other two 0
J < 0:  x(e,+,-) = x(e,-,+) = x, the other two 0
h > 0:  y(i,+) = exp(2h) - 1, y(i,-) = 0        h < 0:  y(i,-) = exp(-2h) - 1, y(i,+) = 0
```

  The largest coupling is `|J| = 1/2 ln(1 + K2 / (2 + c)^2)`, reached at `x = 1`. Because `c` grows with the number of edges, the ceiling falls as the graph grows. Report that curve.

- **A4, dynamics.** With the reactions below, every forward and reverse pair satisfies detailed balance against the weight, and the chain is irreducible. The weight is therefore the unique stationary measure.

```
R1  arm binding    empty pocket -> held by one arm of species S     rate k_off * load(S) * side factor     reverse k_off
R1' foreign arm    empty edge pocket -> held by a foreign arm        rate k_off * c                          reverse k_off
R2  ring closure   one side holds B(e, s_i, s_j), other side empty -> bridged     rate k_close
                   bridged -> held by the i arm only                 rate k_close / (K2 d_j d_c)
                   bridged -> held by the j arm only                 rate k_close / (K2 d_i d_c)
R3  field          empty field pocket -> bound      rate k_h * y(i, s_i) d(i, s_i)      reverse k_h
R4  flip           s_i -> -s_i                      rate k_flip, only while every pocket of unit i is empty
```

  A bridged edge blocks both of its units. The detailed-balance residual of a pair is `|w_a q_ab - w_b q_ba| / max(w_a q_ab, w_b q_ba)`.

- **A5, slow-flip limit.** When flips are much slower than binding, the spins follow a reversible single-flip chain with

```
r_i(s) = k_flip * [ prod over edges e = (i, j) at i of (1 + X_j(e, s_j) + c) / Z_e(s_i, s_j) ] / F_i(s_i)
```

  Its relaxation time is one over its spectral gap. Report it against heat-bath Glauber dynamics on the same instance with attempt rate `k_flip` per spin. Test the limit itself on small chains by lowering `k_flip`. A5 is a limit, not a description of a case's own kinetics: judge cost by `tau_events`.

### Model assumptions

Each is an assumption of the model, not a fact about any chemistry: a buffered bath; pockets that bind independently of each other; a complete change of pocket identity with state; one `K2` for all edges before perturbation; flips fully blocked by any held pocket; no contact between scaffolds; a foreign load that stays exactly constant; and **no bridge that closes with one right arm and one wrong arm**. The last is not modelled. At `K2 = 100` such a ring would weigh about a hundred times the one-arm cross-talk term, and it breaks the product form. G3 must list it.

### Perturbations

A perturbed system keeps the form above with other loads and factors, so A1, A2 and A4 still hold. A3 does not, and that gap is what the noise gate measures.

- **P1, dosing.** Each bridge and field load is multiplied by `exp(dose_sigma * g)`, `g` standard normal. A dosed load may pass 1. It is not clipped.
- **P2, binding-energy spread.** Each factor `d_i`, `d_j`, `d_c` and each field factor `d` is `exp(g * sigma / RT)`, `RT = 0.593` kcal/mol, independently.
- **Draw order.** `random.Random(seed)` and `gauss(0, 1)`. For each draw: the P1 block, for each edge in case order over `(a, b)` = `++, +-, -+, --`, then for each unit `y(+)`, `y(-)`; then the P2 block in the same order, with `d_i`, `d_j`, `d_c` for each species and `d` for each field ligand. Every number is drawn, also for zero loads. Measurement errors come from a second stream, `random.Random(seed + 1000000)`: one block for each draw, in P2's order.
- **Sweep.** The same P2 block is reused at each `sigma` in the case's `sigma_grid`, scaled by that `sigma`. P1 and `c` stay at the case's values.

Spread is fixed by the scaffold design, not redrawn per molecule, so every measure is reported for three kinds of dosing:

1. **Uncalibrated.** The A3 doses.
2. **Calibrated.** For each edge the two species of its rail get one common load: the smallest in `(0, 1]` at which `J_e`, computed with the P2 factors, equals its target. If none exists the load is 1 and the edge is counted in `couplings_out_of_reach`. Field doses then cancel the leftover `u` terms exactly. The draw's P1 error is applied to the new doses. This assumes perfect knowledge and is a best case.
3. **Calibrated with error.** The same, solved from believed factors: each true log factor plus `g' * m / RT`, with `g'` from the second stream and `m` each value in `calibration_error_kcal`. The same block is reused for each `m`.

Calibration and filler are costs per scaffold design and belong in the ledger.

### Measures

- `TV(p_A, p*)` by enumeration, `n <= 16`. This measures **sampling**.
- **Bits lost** `= -log2( p_A(G) / p*(G) )`, signed. One bit lost is half the correct molecules. This measures **search**, and can be negative for a design that samples badly. It is never called exactness. The blank's bits lost is printed beside it.
- **Mode share**: the share of draws whose most probable state under `p_A` is in `G`.
- **Percentiles** are nearest rank: of `N` values sorted upward, quantile `q` is the value at position `ceil(q N)`. The median is `q = 0.5`.
- **Tolerance**, uncalibrated, at each `sigma` of the grid: median and 95th percentile of total variation and of bits lost, and the mode share. The sampling tolerance is the largest grid `sigma` at which, and below which, total variation has median at most 0.05 and 95th percentile at most 0.10 (*choice*). The search tolerance is the same with bits lost at most 1 and 3.3 (*choice*). Zero means below the grid's first value.
- From exact stochastic simulation, sampled at fixed spacing in simulated **time**, never every so many events: events per flip; the integrated autocorrelation time `tau = 1 + 2 * sum of autocorrelations`, taken as the largest among the energy, every spin and every edge product, in time and in events (`tau` in time times mean events per unit time); events per independent sample; and events to first reach `G` from random spins and empty pockets over 1,000 runs, a start inside `G` counting as zero.

## Model F: selection funnel

[`ledger/funnel.py`](ledger/funnel.py) holds the closed forms. They are the reference. Definitions:

- A molecule has `N` sites, each matched, mismatched or open.
- **Per-site depletion.** Every site that is not matched is exposed: `u = mismatched + open`. A molecule survives one pass with probability `r * s^u`. Enrichment between neighbouring counts is `E = 1/s`.
- **Closure.** Each site seals independently with probability `q = 1 - exp(-a / D)`, where `a` is the seal exposure and `D` is 1 for a matched site, the discrimination for a mismatched site and the open discrimination for an open site, each at least 1. A null open discrimination means an open site never seals. A molecule is closed with probability `closed_anyway + (1 - closed_anyway) * (product of q over its sites)`: `closed_anyway`, default 0, is a route to a closed circle that ignores the sites. Closed molecules survive digestion with probability `c`, all others with probability `l`, and `l <= c`.
- **Passes.** `digestions` repeats digestion after one sealing step: `c` and `l` are raised to that power. `rechallenges` is the total number of challenges, so 1 means one round. Each challenge repeats the whole pass on a fresh copy of each survivor, which needs a heritable record of the molecule's site pattern, and survival is the one-challenge survival to that power. For depletion `digestions` must be 1.
- **Odds enrichment** of the class named `target`: its survival over the prior-weighted mean survival of all other classes.
- **Search budget.** With `N_rep` replicas, miss probability `delta` and `L = ln(1/delta)`: a target with prior `2^-b`, survival `Y` and odds enrichment `E_tot` against the whole pool is found with `R` reads when `N_rep 2^-b Y >= L` and `2^-b E_tot (R - L) / L >= 1`.

### Claims to prove or refute

- **F1.** In one challenge, enrichment over a decoy with one mismatched site never exceeds the discrimination, for any exposure, leak and site count. Over `R` challenges the bound is the discrimination to the power `R`. With `closed_anyway > 0` it also never exceeds the target's survival over `(c^digestions * closed_anyway)^rechallenges`.
- **F2.** With a null open discrimination, a target with one or more open sites gets enrichment 1 over decoys that also have an open site and at most 1 over any other decoy. With a finite open discrimination it can close, and the claim does not hold.
- **F3.** Repeating digestion alone does not multiply enrichment against decoys that sealed.
- **F4.** Under per-site depletion a target with `u` exposed sites keeps `r * E^-u` per pass.
- **F5, readout of a Model A instance.** Take the states from `p_A`. Each edge is one site. In the **ideal quench** variant a satisfied edge is matched and an unsatisfied edge is open; this assumes some step bridges every satisfied edge before selection. In the **snapshot** variant an edge is matched only if bridged at that instant, with probability `K2 x d_i d_j d_c / Z_e(s_i, s_j)` for the species `B(e, s_i, s_j)` under the case's loads, independently over edges, and open otherwise. That pattern is drawn once and inherited: with re-challenges a molecule's survival is its pattern's one-challenge survival to that power, averaged over patterns. For both variants report, by exact enumeration: `p_A(G)`; the survival of `G`, weighted by `p_A` over its states; the share of `G` among survivors; the expected number of surviving `G` molecules for the case's `replicas`; and for each read depth `R`, drawn with replacement, the expected `G` reads `R * share`, and `found`: true when `replicas * p_A(G) * survival of G >= L` and `R * share >= L`. With unequal couplings the state with fewest open sites need not be a ground state. The report shows what the operator selects, not what we wish it selected.

## Cases

- **Development**, in `cases/dev/`, written by 6C and open to all.
- **Holdout**, written by 6B from this file alone:
  - at least twelve Model A cases: two or more with one to three edges, so the microstate chain can be built; the rest on K3,3, the Petersen graph, the four-dimensional cube and one graph of 6B's choosing;
  - eight or more with a perturbation, at 2,000 draws for `n <= 10` and 500 for `n = 16`. Six or more of those are **gated**: `n >= 10`, a non-zero field on every unit, one ground state, `|J|` between 0.5 and 1.2, `K2 = 100`, and a blank that loses at least 7 bits (*choice*);
  - three or more **deceptive**: fields non-zero, and no sequence of strictly downhill single flips from the field-aligned state reaches a ground state. They are reported, not gated;
  - stochastic checks only on cases with at most three edges and `|J|` between 0.4 and 0.8, or frustrated cases with `n <= 6` and `|J|` between 0.4 and 0.6; at most 20,000 samples. A run then finishes and a wrong coupling is detectable;
  - no zero coupling, no instance whose every state is a ground state, and no Model F case in which no decoy survives;
  - at least twelve Model F cases, two or more with `closed_anyway > 0`. For each operator and each kind of pass (one digestion, repeated digestion, re-challenge) one or more cases where every class expects 1,000 survivors or more, so the simulation check has power;
  - at least four readout cases, one or more on an instance with no frustration.
- 6B sends 6C the SHA-256 of the holdout manifest before 6A freezes. The cases themselves stay with 6B until then.

### Files

Standard-library Python 3.12 or later, `unittest`, no network. Each command finishes within ten minutes on one core.

```
python3 sim/run.py    ising   CASE.json OUT.json       python3 checks/oracle.py ising   CASE.json OUT.json
python3 sim/run.py    funnel  CASE.json OUT.json       python3 checks/oracle.py funnel  CASE.json OUT.json
python3 sim/run.py    readout CASE.json OUT.json       python3 checks/oracle.py readout CASE.json OUT.json
```

Model A case, schema `gamma.chemical_inference.case/v2`:

```json
{"schema": "gamma.chemical_inference.case/v2", "id": "dev-edge", "n": 2,
 "edges": [[0, 1, 0.8]], "fields": [0.3, -0.2], "K2": 100.0, "crosstalk": 0.0,
 "kinetics": {"k_off": 1.0, "k_h": 1.0, "k_close": 10.0, "k_flip": 1.0},
 "perturbation": null,
 "stochastic": {"samples": 20000, "seed": 1}}
```

`perturbation` is `null` or `{"dose_sigma": 0.02, "energy_sigma_kcal": 0.25, "draws": 2000, "seed": 1, "calibration_error_kcal": [0.05, 0.1], "sigma_grid": [0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4]}`. `stochastic` is `null` when a case is exact only. `crosstalk` is a property of the design and applies with or without a perturbation.

Model A result, from both seats unless marked:

- `exact_marginal` and `target_marginal`: lists of `2^n` probabilities; bit `i` of the index is set when `s_i = +1`. `exact_marginal` is the system with A3 doses and the case's `c`.
- `tv`, `bits_lost`, `ground_states` (sorted state indices), `gap` (null if every state is a ground state), `blank_bits_lost`, `mode_in_ground_states`, `effective_J` (a list in case edge order), `effective_h` (a list over units), `coupling_ceiling`.
- `chain`, for cases with at most three edges: `states`, `transitions` (directed moves), `unpaired`, `detailed_balance_residual`, `communicating_classes`, `marginal_max_error`.
- `relaxation`, for `n <= 10`: `slow_flip.relaxation_time` for the A5 chain and `glauber.relaxation_time` for heat-bath Glauber.
- `perturbed`, when asked: `uncalibrated`, `calibrated` and `calibrated_with_error` (keyed by the error written as a number, such as `"0.05"`), each with `tv`, `bits_lost` and `mode_in_ground_states` as lists over draws; `couplings_out_of_reach`, a list over draws, at the top of `perturbed` for perfect calibration and inside each `calibrated_with_error` block; and `tolerance` with `sigma`, `median_tv`, `p95_tv`, `median_bits_lost`, `p95_bits_lost` and `mode_share` as lists over the grid, plus `sampling_tolerance` and `search_tolerance`.
- `stochastic`, 6A only, when asked: `samples`, `sample_spacing_time`, `events`, `events_per_flip`, `tau_time`, `tau_events`, `state_counts` (`2^n` counts), `first_passage_events`.

Model F case, schema `gamma.chemical_inference.funnel-case/v1`:

```json
{"schema": "gamma.chemical_inference.funnel-case/v1", "id": "dev-closure-8",
 "operator": "closure", "sites": 8,
 "classes": [{"name": "target", "matched": 8, "mismatched": 0, "open": 0, "prior": 1e-6},
             {"name": "one-mismatch", "matched": 7, "mismatched": 1, "open": 0, "prior": 0.999999}],
 "closure": {"seal_exposure": 1.7, "discrimination": 10000, "open_discrimination": null, "circle_recovery": 1.0, "linear_leak": 1e-6},
 "passes": {"digestions": 1, "rechallenges": 1},
 "molecules": 1000000, "seed": 1}
```

`closure` may carry `closed_anyway`. For `"operator": "depletion"` replace `closure` with `{"per_site_survival": 0.5, "base_recovery": 1.0}`. `molecules` is simulated for each class. Model F result: `classes`, a list in case order of `{"name", "survival_exact"}`, with `survivors` and `molecules` added by 6A; plus `odds_enrichment` (null if no other class survives).

Readout case, schema `gamma.chemical_inference.readout-case/v1`: `id`; `ising`, a whole Model A case whose perturbation is null; `operator` with its settings and `passes` as in a Model F case; `replicas`; `reads`, a list; `miss_probability`. The result holds `snapshot` and `ideal_quench`, each with `p_ground`, `ground_survival`, `ground_share_after`, `expected_ground_survivors`, and `reads` as a list of `{"reads", "expected_ground_reads", "found"}`.

A seat may propose a change to these formats on the bus before the freeze.

## Gates

**G1, exactness.** Passes when, on every Model A holdout case:

1. 6A's and 6B's exact marginals agree to `1e-12` in every entry, and both are within `1e-10` total variation of `p*`.
2. For cases with at most three edges, both seats' microstate chains have the same number of states and transitions, every transition paired, a detailed-balance residual below `1e-12`, and one communicating class.
3. Where the case asks for it, 6A's stochastic run, with samples at least three `tau` apart in time (*choice*: one decaying mode then keeps a correlation near 0.25 percent), matches 6B's exact marginal: a chi-square test on the histogram over all `2^n` states (states pooled to an expected count of five) with `p >= 0.001` divided by the number of such cases, and every spin mean and edge correlation within 4.5 standard errors. As a control, the same test must reject the target law of the same case with every coupling multiplied by 1.2, and, when a field is non-zero, with every field's sign flipped. The scorer computes both.
4. For perturbed cases, 6A's and 6B's total variation and bits lost agree draw by draw to `1e-9`, for every kind of dosing, and so do the tolerance sweep and the edges out of reach.
5. The seats agree to `1e-9` on the effective couplings and fields, and with the scorer on the ground states, the gap, the blank's bits lost and the coupling ceiling.

**G1 noise.** Two results, sampling and search, from the gated cases. Each compares the worst case's tolerance with the ledger's sourced figures for how well a binding energy is known: designed from sequence, measured pair by pair, and between two syntheses of one sequence. Those figures come from free strands in solution. Carrying them to a pocket on a scaffold is an extrapolation, so by INTENT they can fail a design but cannot pass one. The result is one of:

- **fails uncalibrated**: the tolerance is below the low end of the range for designs from sequence. The calibrated-with-error numbers then say how well each constant must be measured;
- **not failed**: the tolerance reaches that low end. This is not a pass;
- **measure first**: no figure has status measured or reported.

The spread of 0.25 kcal/mol in the development cases is an assumed number. It decides nothing.

**G2, funnel.** Passes when, on every Model F and readout holdout case, 6A's exact values, 6B's exact values and the ledger's closed forms agree to a relative `1e-9`; 6A's simulated survivor counts, for classes with at least 400 expected survivors, have an exact two-sided binomial tail (twice the smaller tail, capped at 1) of at least `1e-6`; and 6B has confirmed or refuted F1 to F4 from the definitions above without reading `ledger/funnel.py`'s code. A disagreement is settled by finding which side is wrong.

**G3, decision.** 6C writes it and 6B attacks it under the canonical [Gate A / Gate B rules in GOALS.md](GOALS.md#gates). A candidate **survives** Gate B when, with every unsettled input at the end of its range most favourable to chemistry, it beats the named digital baseline by at least `10×` in any named real measure (cost, wall-plug energy, scalability, performance, or quality) at matched deliverables (*choice*: unsettled inputs are not known more closely than that). Gate A existence/fidelity work is not vetoed by day-one assay dollars. The decision is one of:

- **propose** one bench measurement, named, with its pass thresholds. It may rest only on measured, reported or exact inputs, or name the unsettled input as the thing the bench measures;
- **stop**: no candidate survives. This may rest on an assumed, extrapolated or unverified input only if it holds at the end of that input's range most favourable to chemistry, and the range is stated;
- **measure first**: the listed inputs decide the outcome and no range settles it.

G3 lists what the models leave out, including the mis-bridged ring and any closure route that ignores the sites.

## What a result may say

"Model A samples the programmed objective exactly under its stated assumptions" is a permitted sentence. "The chemistry samples the objective" is not. A funnel number computed from an unverified input is a what-if, and is written as one.
