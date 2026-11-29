# Obligation O5 Resolution: SciPy / HiGHS Checkable Proof Capability

Date: 2026-11-28 (UTC)
Status: **SETTLED** (before any fresh-panel selection or execution)
Reproducer: [`probe_o5_highs.py`](probe_o5_highs.py)

## Question (O5)

Does the HiGHS MIP solver bundled with SciPy (`scipy.optimize.milp`) export a retained,
independently checkable proof of MIP infeasibility or MIP dual bounds (for example VIPR or
VeriPB), or only an uncertified solver status and scalar bound?

## Empirical Finding

Probed directly on two pinned local runtimes with `probe_o5_highs.py`:

| Runtime | Python | SciPy | NumPy | Bundled HiGHS | `milp` supported options | Binary option scan (`vipr`, `veripb`, `proof`, `certif`) | Checkable MIP proof export | Root LP duals (`linprog`) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| System Python | 3.14.2 | 1.18.0 | 2.4.3 | 1.12.0 (`4f96ee8`) | `disp`, `mip_rel_gap`, `node_limit`, `presolve`, `time_limit` | 0 hits in `_highs_options.cpython-314-darwin.so` | **No** | **Yes** (`ineqlin.marginals`, `eqlin.marginals`) |
| Repo `.venv` | 3.14.2 | 1.17.0 | 2.4.1 | 1.8.0 (`222cce7`) | `disp`, `mip_rel_gap`, `node_limit`, `presolve`, `time_limit` | 0 hits in `_highs_options.cpython-314-darwin.so` | **No** | **Yes** (`ineqlin.marginals`, `eqlin.marginals`) |

On the integer-infeasible probe (`2x = 1`, `x in {0, 1}`), `scipy.optimize.milp` returns only
the eight fields `['fun', 'message', 'mip_dual_bound', 'mip_gap', 'mip_node_count', 'status',
'success', 'x']` with `status = 2`, `mip_dual_bound = None`, and no proof object. On the
integrality-gap probe (`min x + y` s.t. `x + y >= 1.5`, `x, y in {0, 1}`), it returns scalar
`fun = 2.0`, `mip_dual_bound = 2.0`, and no branch-and-bound or cutting-plane proof.

By contrast, `scipy.optimize.linprog(..., method="highs")` returns LP dual marginals
(`eqlin.marginals`, `ineqlin.marginals`), which can be rounded to exact integer potentials and
verified independently by Lemma 2 (zero floating-point trust).

## Binding Evidence Policy

Three evidence classes are strictly separated in every arm, receipt, and summary table:

1. **Feasible dictionary (certified upper bound):** any dictionary `D` accepted by the
   independent replay checker and capped rule checker.
2. **Checkable relaxation bound (certified lower bound):** exact integer potentials verified
   independently by Lemma 2 (for example, the root LP dual of HiGHS or a Lagrangian dual),
   block rank `r`, or a disjoint-position packing witness.
3. **Integer infeasibility / branch-and-bound proof (certified lower bound):** a retained
   proof artifact verified by a separate checker (for example, `bits-defect-tree/v1` or
   `bits-hybrid-certificate/v1`). A solver's `INFEASIBLE` status or scalar `mip_dual_bound`
   is **not** a checkable proof.

### Consequence for Comparison Design

- **HiGHS MIP is kept as a strong performance baseline**, never removed or handicapped.
- Every scoreboard reports **independently certified verdicts** and **solver-claimed verdicts**
  in **separate columns**.
- No method may be claimed to beat HiGHS at solving merely because it exported a checkable
  certificate where HiGHS returned an uncertified `INFEASIBLE` or optimal MIP status.
- In the primary Rung 3 certified-verdict comparison, HiGHS contributes its replayed feasible
  dictionaries (certified upper bounds) and its Lemma-2-verified root-LP integer potentials
  (certified relaxation bounds), while its MIP dual bound and MIP infeasibility decisions are
  reported explicitly alongside as solver-claimed performance baselines.
