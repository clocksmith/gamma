# Exploratory record: same-parent crossed probe of 2026-12-06

**Status:** exploratory. Not preregistered, not sealed, not evidence for any rung. Kept so the
number that motivated the transfer audit can be checked.

## What was reported

The owner's message of 2026-12-06T20:02Z (Antigravity session `2d9093aa`) reported a fresh diagnostic
on the secant_regen_v1 worker: for each seed, one parent and one history artifact were generated with
the real worker; that parent was frozen; the initial and newer proposers were crossed with reset and
retained history. Each cell cost 48 proposal and 80 scoring oracle calls; the parent-generation step
was separate. There were 12 seeds per family and 16 evaluation tasks per cell.

| Family | Newer proposer wins, reset | Newer proposer wins, retained | Retaining history helps the fixed proposer |
| --- | --- | --- | --- |
| Twisted Huber valley | 8/12 | 8/12 | 3/12 |
| Anisotropic gated MLP | 10/12 | 7/12 | 8/12 |

The message itself noted "no repository changes or full sealed campaign were run". The script, seeds,
and receipts were not retained. The 10/12 vs 7/12 difference is not significant by itself (a
difference in two sign counts of 12; the Gemini review the same day estimated p ≈ 0.37).

## Reconstruction

[`probe.mjs`](probe.mjs) rebuilds the described design from the pinned `self_transform_secant_regen_v1`
code (rule `secant_qn_no_rollback`, preprocessing from `protocol.crossed-audit.json`), with every
worker call checked bit-for-bit against an in-process run.

- **Budget, derived:** a proposal costs `metaSteps × (1 + support × (innerSteps + 1))` oracle calls and
  a score costs `tasks × (innerSteps + 1)`. 80 scoring calls on 16 tasks gives `innerSteps = 4`; then 48
  proposal calls has the single solution `metaSteps = 3`, `support = 3`. The script asserts 48 and 80.
- **Assumed:** one parent generation ("the common parent-generation step"); seeds 1311000–1322000.
  The original seeds are unknown, so this is a reconstruction of the design, not a replication.

Receipt: `.work/transfer-audit-crossed-probe-reconstruction-01.json`
(SHA-256 `c5ff7f76c0459e82e1ec4b2611977bea2f9317ed585e51b783b96e3dfcc6a6b7`), written once, with the
SHA-256 of every source file. A second cold run from the same script produced identical rows, summary
and source hashes. 120 proposals and 96 scores, all with exact worker/direct parity; 2 min 55 s on one Mac.

```
node projects/self_transform/self_transform_transfer_audit_v1/exploratory/crossed-probe-2026-12-06/probe.mjs <new-receipt-path>
```

## Result

| Family | Newer proposer wins, reset | Newer proposer wins, retained | Retaining history helps the fixed proposer |
| --- | --- | --- | --- |
| Twisted Huber valley | 12/12 (p = 0.00024) | 12/12 (p = 0.00024) | 6/12 |
| Anisotropic gated MLP | 8/12 (p = 0.19) | 7/12 (p = 0.39) | 4/12 |

The reported pattern does not reproduce. On gated MLP the reconstruction gives 8/12 against 7/12, not
10/12 against 7/12, and retaining history helped the fixed proposer on 4/12 seeds, not 8/12. On Huber,
after one short generation the newer proposer wins every seed in both conditions, unlike the sealed
n = 24 audit at full budget (18/24 reset, 16/24 retained). The difference between the two attempts
is itself the point the audit has to handle: at small budgets the answer depends on design choices
(parent generations, meta-steps, seeds) that the original record did not keep.

No transfer signal from this probe is carried into step 3.
