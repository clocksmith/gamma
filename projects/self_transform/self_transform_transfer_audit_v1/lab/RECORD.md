# Step 3 development record (2026-12-06)

**Status:** development only. Nothing sealed, no claim. The audit did not qualify on planted controls,
so the sealed run should not start in this form.

## Question and scoring

Each candidate compares an evolving proposer E with a fixed proposer F on one frozen parent P from a
4-generation self-applied secant lineage. A cell is a full-budget proposal (390 oracle calls) plus a
64-task held-out score (512 calls). The four cells are E/F crossed with reset/retained history H.

- **Truth:** 12 independent replicates of all four cells, separate from the pool every method reads.
  The minimum gain is 1% relative loss, with a one-sided 97.5% t bound. Classes are TRANSFERS (the
  reset contrast gains), NEEDS_STATE (only the retained contrast gains), NO_GAIN and UNDEFINED
  (incompatible state).
- **Scored separately:** transfer balanced accuracy and Brier on compatible candidates; attribution
  (proposer / history / both / neither) balanced accuracy; refusal recall and precision on
  incompatible state; oracle calls.
- **Budget:** every method gets 16 cells (14,432 calls) per candidate. A method is charged for every
  cell it reads, every failed attempt, and one charged retry after a failure. The incompatible-state
  attempts are rejected by the oracle window before any query, so they cost 0 calls; there are 384 per
  receipt.
- **Methods:**
  1. End-to-end: 2-generation chains with E and with F, then held-out scores.
  2. Reset-only paired.
  3. Best fixed proposer with the same saved work (retained-only paired).
  4. Fixed-n 2x2 factorial (4 per cell).
  5. Base rate.
  6. The adaptive audit: a zero-cost compatibility check, then replicates only for unresolved contrasts.
  7. The audit capped at 8 cells (half budget).

  Baselines that run retained cells refuse when every retained attempt fails.
- **Tuning:** each method's threshold, plus the audit's `n0` and cap, is tuned on 24 tune lineages
  (seeds 1611000-1622000, both families), frozen with the evaluator's SHA-256, then applied to 24 check
  lineages (1711000-1722000). The reserved confirmation seeds 1411000-1434000 were not touched.
- **Uncertainty:** a paired bootstrap over parent lineages (2,000 resamples) and a one-sided sign test
  over lineages on the same class-weighted metric.
- **Bars:**
  - A: +0.15 transfer BA over the best baseline, with the CI above 0 and sign p < 0.025.
  - B: the half-budget audit within 0.05 of the factorial (CI lower bound above -0.05) at no more than
    half its calls.
  - Claim gate: at least 5 realized TRANSFERS among real held-out lineages; the number is proposed.

## Rounds

| Round | Planted TRANSFERS (F damaged) | Realized TRANSFERS, check | Notes |
| --- | --- | --- | --- |
| 1 | `small_steps` `{45:-4, 46:-4}` | 1 of 24 planted, 1 of 24 real | Effects near 1% against 5-30% replicate SD; superseded |
| 2 | `loose_first_step` `{45:+4, 50:+6}` | 16 of 24 planted, 1 of 24 real | Chosen from `pilot_constructions.mjs` on tune seeds |

NEEDS_STATE could not be planted. Retained history changes only the first of six meta-steps, and the
`qn_mix {47:+3}` construction realized 1 of 24 in each round. NO_GAIN controls (E = F) realized 24 of
24, and UNDEFINED controls (the other family's history) 24 of 24.

## Round 2 check results (24 lineages; 120 candidates)

Planted candidates qualify the audit; they do not show it predicts transfer on real work.

| Method | Transfer BA, planted | Attribution BA, planted | Refusal R/P | Mean calls, planted | Transfer BA, real |
| --- | --- | --- | --- | --- | --- |
| End-to-end | 0.302 | 0.255 | 0 / - | 13,848 | 0.609 |
| Reset-only | **0.532** | 0.293 | 0 / - | 14,432 | 0.457 |
| Retained-only | 0.333 | 0.250 | 1 / 1 | 10,824 | 0.457 |
| Factorial | 0.470 | **0.431** | 1 / 1 | 12,628 | 0.391 |
| Base rate | 0.333 | 0.250 | 0 / - | 0 | 0.500 |
| Audit | 0.422 | 0.264 | 1 / 1 | 9,668 | 0.391 |
| Audit, half | 0.351 | 0.407 | 1 / 1 | 5,412 | 0.391 |

Paired by lineage, on planted candidates:

- **Audit vs reset-only:** -0.110, 95% CI [-0.272, -0.042]. 1 lineage better, 7 worse.
- **Audit vs factorial:** -0.048, CI [-0.140, -0.006].
- **Half-budget audit vs factorial:** -0.119, CI [-0.258, -0.044].
- **Audit vs base rate:** +0.089, CI [+0.003, +0.216].

Bar A fails, bar B fails, and attribution is not at least the factorial's.

The real set has one genuine TRANSFERS in 24 lineages (one in the tune set as well). Its metrics rest
on that single positive and are not interpretable: the claim gate requires at least 5.

## What the rounds show

1. **The audit spends on the wrong question.** Reset-only puts all 16 cells on the contrast that
   carries the transfer signal and catches 11 of 17 transfers. The audit splits the same budget across
   the reset, retained and history contrasts and catches 6; at half budget it catches 2. With replicate
   SD of 10-30% against a 1% threshold, the extra attribution and needs-state questions take the budget
   the transfer call needs.
2. **Equal tuning matters.** With the baselines' thresholds fixed at 0.975 and only the audit tuned,
   round 1 showed the audit at 0.54 transfer BA against the factorial's 0.32. Tuning every method on
   the same grid turned that into 0.54 against 0.56.
3. **Refusal is mechanically easy here.** A mismatched objective id or dimension is caught by metadata
   at no cost and by the oracle window on the first attempt. A harder case, a compatible-looking but
   stale history, is not covered.
4. **Genuine transfers are rare.** About 1 in 24 real lineages, at 4 generations and full cell budget.
   Reaching 5 genuine transfers in a sealed set would need on the order of 120 real lineages.
5. **Retained-only is blind to the round-2 plant by construction.** The damaged parameters are inert
   once secant history exists, so it is a weak test of that baseline.

## Files

- `core.mjs`: lineages, cells and chains, with oracle counters.
- `cells.mjs`: receipt generator, write-once.
- `pilot_constructions.mjs`: pilot of the planted constructions.
- `evaluate.mjs`: methods, tuning, scoring and bars.
- `test.mjs`: contract checks, run by `npm --prefix projects/self_transform test`.

Receipts are in `.work/transfer-audit-dev-*`:

- `pilot-01`
- `pilot-constructions-01.txt`
- `tune-0{1,2}`, `check-0{1,2}`
- `config-0{1,2}`, the frozen tuning
- `analysis-0{1,2}` (`.json` and `.txt`)

Round-1 cells came from an earlier `cells.mjs`, SHA-256 `c642815f...`, recorded in the receipt. That
revision is not preserved, and its construction is the current `small_steps` variant; it has not been
replayed. Each round-2 receipt spent 7,273,728 cell calls, 618,624 calibration calls and 37,440
lineage calls.

```bash
L=projects/self_transform/self_transform_transfer_audit_v1/lab
node $L/cells.mjs tune .work/<tune>.json qn_mix loose_first_step
node $L/cells.mjs check .work/<check>.json qn_mix loose_first_step
node $L/evaluate.mjs tune .work/<tune>.json .work/<config>.json
node $L/evaluate.mjs check .work/<check>.json .work/<config>.json .work/<analysis>.json
```
