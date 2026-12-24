# Chemical Inference protocol

[INTENT](INTENT.md) · [GOALS](GOALS.md) · [README](README.md)

**Status: draft 0. Nothing is frozen.** Seat 6B challenges this text first. Seat 6C then freezes it by recording the commit and SHA-256 in the README's freeze record. A change after a freeze is a new freeze.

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
p*(s) = exp( sum_{(i,j) in E} J_ij s_i s_j + sum_i h_i s_i ) / Z
```

### Parts

- Unit `i` carries one edge pocket for each edge at `i` and one field pocket. A pocket's identity follows the unit's state: pocket `(i, e, a)` is exposed only while `s_i = a`.
- For each edge `e = (i, j)` and each `a, b` in `{+1, -1}` there is a bridge species `B(e, a, b)`. Its first arm binds pocket `(i, e, a)`. Its second arm binds pocket `(j, e, b)`. Its load `x(e, a, b)` is its binding constant times its concentration, a dimensionless number.
- For each unit there are two field ligands `L(i, a)` with loads `y(i, a)`.
- The bath is buffered: loads do not change as molecules bind.
- `K2` is the dimensionless ring-closure constant: the weight of a molecule that holds both pockets of an edge, relative to the same molecule held by one arm.

### Microstate and weight

A microstate is the spins plus, for every edge `e = (i, j)`, one of:

- the `i` side is empty or holds the first arm of `B(e, s_i, b')` for `b'` in `{+1, -1}`, and independently the `j` side is empty or holds the second arm of `B(e, a', s_j)` for `a'` in `{+1, -1}`;
- or the edge is bridged: one molecule of `B(e, s_i, s_j)` holds both pockets;

plus, for every unit, a field pocket that is empty or bound.

The unnormalised weight is the product of `x(e, s_i, b')` for each `i` side held by one arm, `x(e, a', s_j)` for each `j` side held by one arm, `K2 * x(e, s_i, s_j)` for each bridged edge, and `y(i, s_i)` for each bound field pocket.

### Claims to prove

```
X_i(e, a) = x(e, a, +1) + x(e, a, -1)        X_j(e, b) = x(e, +1, b) + x(e, -1, b)
Z_e(a, b) = (1 + X_i(e, a)) (1 + X_j(e, b)) + K2 x(e, a, b)
F_i(a)    = 1 + y(i, a)
```

- **A1, marginal.** Summing the weight over everything but the spins gives `p_A(s) = prod_e Z_e(s_i, s_j) * prod_i F_i(s_i) / Z_A`.
- **A2, effective objective.** For any loads, `p_A` is an Ising law with

```
J_e   = 1/4 ln[ Z_e(+,+) Z_e(-,-) / ( Z_e(+,-) Z_e(-,+) ) ]
u_e,i = 1/4 ln[ Z_e(+,+) Z_e(+,-) / ( Z_e(-,+) Z_e(-,-) ) ]
u_e,j = 1/4 ln[ Z_e(+,+) Z_e(-,+) / ( Z_e(+,-) Z_e(-,-) ) ]
h_i   = 1/2 ln[ F_i(+) / F_i(-) ] + sum over edges e at i of u_e,i
```

- **A3, compiler.** With the coordinate-local doses below, `p_A = p*` exactly.

```
eta = exp(2 |J|) - 1                     realisable only if K2 >= 4 eta
x   = 2 eta / ( (K2 - 2 eta) + sqrt( K2 (K2 - 4 eta) ) )       so x <= 1
J > 0:  x(e,+,+) = x(e,-,-) = x, the other two 0
J < 0:  x(e,+,-) = x(e,-,+) = x, the other two 0
h > 0:  y(i,+) = exp(2h) - 1, y(i,-) = 0        h < 0:  y(i,-) = exp(-2h) - 1, y(i,+) = 0
```

  The largest coupling is `|J| = 1/2 ln(1 + K2/4)`, reached at `x = 1`. More bridge molecules past that point weaken the coupling.

- **A4, dynamics.** With the reactions below, every forward and reverse pair satisfies detailed balance against the weight, and the chain is irreducible. The weight is therefore the unique stationary measure.

```
R1  arm binding    empty pocket -> held by one arm of species S     rate k_off * load(S)     reverse k_off
R2  ring closure   one side holds B(e, s_i, s_j), other side empty -> bridged   rate k_close   reverse k_close / K2, to either side
R3  field          empty field pocket -> bound      rate k_h * y(i, s_i)       reverse k_h
R4  flip           s_i -> -s_i                      rate k_flip, only while every pocket of unit i is empty
```

  A bridged edge blocks both of its units.

- **A5, slow-flip limit.** When flips are much slower than binding, the spins follow a reversible single-flip chain with

```
r_i(s) = k_flip * [ prod over edges e = (i, j) at i of (1 + X_j(e, s_j)) / Z_e(s_i, s_j) ] / F_i(s_i)
```

  Report its relaxation time against single-flip Glauber dynamics on the same instance. This is the kinetic price of the design: a unit must shed every bridge before it can flip, even downhill.

### Model assumptions

Each is an assumption of the model, not a fact about any chemistry: a buffered bath; pockets that bind independently of each other; a complete change of pocket identity with state; one `K2` for all edges before perturbation; flips fully blocked by any held pocket; no contact between scaffolds.

### Perturbations

A perturbed system is still Model A with other numbers, so A1, A2 and A4 still hold. A3 does not, and that gap is what gate G1 measures.

- **P1, dosing.** Each non-zero load is multiplied by `exp(0.02 g)`, `g` standard normal, independently for each species.
- **P2, binding-energy spread.** Each pocket and arm pair has its binding constant multiplied by `exp(g * sigma / RT)`, and each bridge its closure weight likewise, independently. `RT = 0.593` kcal/mol. `sigma` is 0.25 kcal/mol (standard) or 0.40 (harsh). With side factors `d_i`, `d_j` and closure factor `d_c`, the side loads become `x d_i` and `x d_j`, and the bridged weight becomes `K2 x d_i d_j d_c`.
- **P3, cross-talk.** Every arm in the bath also binds every edge pocket that is not its own, without bridging, at `1e-3` of its own load. Each edge pocket gains a load of `1e-3 * T`, where `T` is twice the sum of all bridge loads in the bath. This grows with the number of edges.

The standard perturbation is P1, P2 at 0.25 and P3 together. Spread is fixed by the scaffold design, not redrawn per molecule, so report every fidelity number twice: uncalibrated, and with doses re-solved knowing the perturbed constants. Calibration is a cost per design and belongs in the ledger.

### Measures

- `TV(p_A, p*)` by enumeration, `n <= 16`.
- **Bits lost** `= -log2( p_A(G) / p*(G) )`, where `G` is the set of maximisers of `p*`. One bit lost is half the correct molecules.
- Whether the most probable state under `p_A` is in `G`.
- From exact stochastic simulation: events per flip, integrated autocorrelation time of the energy in events, events per independent sample, and events to first reach `G` from random spins and empty pockets.

## Model F: selection funnel

[`ledger/funnel.py`](ledger/funnel.py) holds the closed forms. They are the reference. Definitions:

- A molecule has `N` sites, each matched, mismatched or open.
- **Per-site depletion.** A molecule with `u` exposed sites survives with probability `r * s^u`. Enrichment between neighbouring defect counts is `E = 1/s`, and a target with `u` exposed sites keeps `E^-u`.
- **Closure.** Each site seals independently with probability `q = 1 - exp(-a / D)`, where `a` is the seal exposure and `D` is 1 for a matched site, the discrimination for a mismatched site and the open discrimination for an open site. A molecule with every site sealed is closed. Closed molecules survive digestion with probability `c`, all others with probability `l`.
- **Passes.** Repeating digestion raises `c` and `l` to the number of digestions. A re-challenge repeats sealing and digestion on a fresh copy of each survivor, and needs a heritable record of the state.
- **Search budget.** With `N_rep` replicas, total yield `Y`, total enrichment `E_tot`, `R` reads and miss probability `delta`, a target with prior `2^-b` is found when `N_rep 2^-b Y >= ln(1/delta)` and the reads hold at least `ln(1/delta)` expected copies of it.

### Claims to prove or refute

- **F1.** Single-mismatch enrichment never exceeds the discrimination, for any exposure, leak and site count.
- **F2.** A target with one or more open sites gets enrichment 1 from closure selection.
- **F3.** Repeating digestion alone does not multiply enrichment against decoys that sealed.
- **F4.** Under per-site depletion a target with `u` exposed sites keeps `E^-u`.
- **F5.** For a holdout Ising instance, take the mix of states from `p_A` and report usable bits against read depth for both selection operators.

## Cases

- **Development**, in `cases/dev/`, written by 6C and open to all.
- **Holdout**, written by 6B from this file alone: at least twelve Model A cases on K3,3, the Petersen graph, the four-dimensional cube and one graph of 6B's choosing, and at least twelve Model F cases. At least three Model A cases must be deceptive: greedy single-flip descent from the field-aligned state misses every ground state. For stochastic checks keep `n <= 6` and `|J| <= 0.6`, so a run finishes.
- 6B sends 6C the SHA-256 of the holdout manifest before 6A freezes. The cases themselves stay with 6B until then.

### Files

Standard-library Python 3.12 or later, `unittest`, no network, seeded with `random.Random(seed)`. Each command finishes within ten minutes on one core.

```
python3 sim/run.py    ising  CASE.json OUT.json        python3 sim/run.py    funnel CASE.json OUT.json
python3 checks/oracle.py ising CASE.json OUT.json      python3 checks/oracle.py funnel CASE.json OUT.json
```

Model A case, schema `gamma.chemical_inference.case/v1`:

```json
{"schema": "gamma.chemical_inference.case/v1", "id": "dev-edge", "n": 2,
 "edges": [[0, 1, 0.8]], "fields": [0.3, -0.2], "K2": 100.0,
 "kinetics": {"k_off": 1.0, "k_h": 1.0, "k_close": 10.0, "k_flip": 1.0},
 "perturbation": null,
 "stochastic": {"samples": 20000, "seed": 1}}
```

`perturbation` is `null` or `{"dose_sigma": 0.02, "energy_sigma_kcal": 0.25, "crosstalk": 0.001, "draws": 200, "seed": 1}`. `stochastic` is `null` when a case is exact only.

Model A result: `exact_marginal` and `target_marginal` (lists of `2^n` probabilities; bit `i` of the index is set when `s_i = +1`), `tv`, `ground_states`, `bits_lost`, `effective_J`, `effective_h`, and when asked `perturbed` (`tv` and `bits_lost` as lists over draws, uncalibrated and calibrated) and `stochastic` (`samples`, `events`, `events_per_flip`, `tau_events`, `energy_histogram`, `edge_correlations`, `first_passage_events`).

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

For `"operator": "depletion"` replace `closure` with `{"per_site_survival": 0.5, "base_recovery": 1.0}`. Model F result: for each class `survival_exact` and `survival_simulated` with its standard error, plus `odds_enrichment` for the class named `target`.

A seat may propose a change to these formats on the bus before the freeze.

## Gates

**G1, exactness.** Passes when, on every Model A holdout case:

1. 6A's and 6B's exact marginals agree to `1e-12` in every entry, and with ideal doses both are within `1e-10` total variation of `p*`.
2. For cases with at most three edges, the explicit microstate chain has every transition paired, a detailed-balance residual below `1e-12`, and one communicating class.
3. Where the case asks for it, 6A's stochastic run matches 6B's exact marginal: samples spaced at least five autocorrelation times apart, a chi-square test on the energy histogram (levels pooled to an expected count of five) with `p >= 0.001` divided by the number of cases, and every edge correlation within 4.5 standard errors.

**G1 noise.** Under the standard perturbation, uncalibrated, the median bits lost is at most 1 and the 95th percentile at most 3.3, on every holdout case. If that fails, the same test with calibration is reported beside it, and the result is recorded as: needs calibration, or fails. The harsh setting is reported, not gated.

**G2, funnel.** Passes when 6A's simulation and 6B's independent calculation agree with the closed forms on every Model F holdout case within five standard errors at a million molecules or more, and 6B has confirmed or refuted F1 to F4 from the definitions above without reading `ledger/funnel.py`'s code. A disagreement is settled by finding which of the three is wrong.

**G3, decision.** 6C writes it and 6B attacks it. It is one of:

- propose one bench measurement, named, with its pass thresholds;
- stop: no candidate survives, with the reason;
- measure first: the listed inputs decide the outcome and are assumed, extrapolated or unverified.

A decision may not rest on an input whose status is assumed, extrapolated or unverified.

## What a result may say

"Model A samples the programmed objective exactly under its stated assumptions" is a permitted sentence. "The chemistry samples the objective" is not. A funnel number computed from an unverified input is a what-if, and is written as one.
