# Simulators (seat 6A)

Models A and F as [PROTOCOL.md](../PROTOCOL.doc.jsonl) defines them. Standard library only. Every result here is about a model, not about a laboratory.

```bash
python3 sim/run.py ising   CASE.json OUT.json
python3 sim/run.py funnel  CASE.json OUT.json
python3 sim/run.py readout CASE.json OUT.json
```

| File | Holds |
| --- | --- |
| `model_a.py` | Doses, marginals, effective couplings and fields, fidelity measures |
| `chain.py` | The explicit microstate chain for small cases, built from the definitions and checked against the closed form |
| `perturb.py` | Dosing error, binding-energy spread, cross-talk, calibration, tolerance sweep; its header fixes the order of random numbers |
| `gillespie.py` | Event-by-event simulation, sampled at fixed intervals of simulated time |
| `relax.py` | Spectral gaps, integrated autocorrelation times, claim A5 against Glauber dynamics |
| `model_f.py` | Selection funnel, molecule by molecule |
| `readout.py` | What a selection operator does to a Model A instance (claim F5) |
| `stats.py` | Autocorrelation time, chi-square and binomial tails |

## Claims on Model A

A1 to A4 are checked numerically in `test_model_a.py`, on the development cases and on small systems with every load different. A5 is checked in `test_stochastic.py`.

**A5 in terms of the couplings.** With ideal doses, a satisfied edge has `(1 + c + x) / Z_e = exp(-2|J_e|) / (1 + c + x_e)` and an unsatisfied one `1 / (1 + c + x_e)`. So

```
r_i = k_flip * exp( -2 * sum of |J_e| over satisfied edges at i ) / ( F_i(s_i) * prod over edges at i of (1 + c + x_e) )
```

A unit pays for each satisfied edge even when the flip lowers the energy. Glauber dynamics pays only for the net change. The gap between them therefore grows with coupling strength and degree.

**Bridge occupancy.** With ideal doses a satisfied edge is bridged with probability `K2 x / Z_e = 1 - exp(-2|J_e|)` at any instant.

## Claims on Model F

Write `S = l' + (c' - l') C` for one challenge, where `C` is the probability that every site seals and `c'`, `l'` are `c` and `l` raised to the number of digestions.

- **F1 holds for one challenge, given D >= 1.** The decoy has `C1 = C0 q'/q`, so `C1 <= C0`. If `c' >= l'` then `S0/S1 <= C0/C1 = q/q'`; otherwise `S0/S1 <= 1`. Since `1 - exp(-t)` is concave and zero at zero, `q' = 1 - exp(-a/D) >= (1 - exp(-a)) / D = q/D`, so `q/q' <= D`. The bound is approached only as the exposure, and with it the yield, goes to zero. With `R` challenges the ratio is raised to the power `R` and the bound is `D^R`. With `closed_anyway = w` both closing probabilities become `w + (1 - w) C`, which only lowers the ratio, and the decoy survives each challenge at least with `c' w`, so the enrichment is also at most the target's survival over `(c' w)^R`.
- **F2 holds only against decoys that also have an open site, and only when open sites never seal.** Then both survive at `l'` and the enrichment is 1. Against a decoy with no open site it is at most 1. With a finite open discrimination an open target can close and the claim fails.
- **F3 holds.** With `c > l`, more digestions send `l'/c'` to zero and the enrichment rises to `q/q'`, never past it.
- **F4 holds.** The target keeps `r * E^-u` per pass.
- **F5.** Computed by `readout.py`, not proved. Two consequences follow at once. Closure cannot change the share of the ground state on an instance where every state leaves an edge unsatisfied. And no operator here sees the fields, so it cannot tell apart two states that satisfy the same edges.
