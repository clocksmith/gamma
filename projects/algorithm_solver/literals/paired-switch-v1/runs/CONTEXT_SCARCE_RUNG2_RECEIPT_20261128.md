# BITS `paired-switch-v1` Context-Scarce Rung 2 Receipt (2026-11-28)

**Model:** `/home/x/models/hf/Qwen/Qwen3-4B-Instruct-2507-cdbee75f` (`bfloat16`, ROCm 7.2, `Radeon 8060S Graphics` on `jupiter`, reserved slot `--reserved-token-id 151670`)  
**GPU Reservation:** `agent-bus` leases `jupiter-gpu` + `jupiter` (`s_mwyyzsok8f0089028b83`, cleanly released upon completion) + whole-run `ExclusiveGpuLease` (`fcntl.flock` + `0.5s` continuous `rocm-smi --showpids` watchdog, **0 mid-run intrusions** across both runs: `2,348` polls on `train`, `2,102` polls on `val`)  
**Scope Boundary:** Self-distillation isolated from session reuse; `Qwen3-4B-Instruct-2507` only (no Gemma added)  
**Holdout Status:** `SEALED` (untouched)  
**Rung 4 Status:** `LOCKED_PENDING_RUNG3_WIN`  

## Executive Outcome

- **Experimental Question:** When the helper manual is absent at generation time (`compact_signature`), can a single learned input embedding row (`E_in[<H0>]`), trained via switch-visible full-manual context distillation before the switch, produce verified post-call solves that an equally adapted `score_only` arm (`delta_in = 0`) misses—and justify itself against retaining a cheap ~63-token summary (`cheap_summary`)?
- **Verdict:** **`RUNG2_CONTEXT_SCARCE_NOT_EARNED`** on both `train` (`DEV_PROBLEMS`, 3 families) and fresh disjoint `val` (`DEV_VAL_PROBLEMS`, 3 families). **Stopped honestly before Part 1B free search and before Rung 3.**
  1. **First Gate (Part 1A — verified solves caused by `E_in[<H0>]` under `compact_signature`, holding `shared_delta_out` fixed):** **FAILED (`0/18` joint-only verified solves across all 6 families).**
     - `train` (`9` helper-dependent problems): `score_only = 2/9 (22.2%)`, `score_and_input = 2/9 (22.2%)` (`joint_only = 0`, `score_only = 0`).
     - `val` (`9` helper-dependent problems): `score_only = 3/9 (33.3%)`, `score_and_input = 2/9 (22.2%)` (`joint_only = 0`, `score_only = 1` regression on `cal_02`).
  2. **Rung 2 Interaction & Fresh-Family Replication:** **DID NOT REPLICATE TO `val`.**
     - On `train`, controlled next-decision multiple-choice accuracy (`decision_choice_correct`) showed a `+33.3 pp` 2x2 interaction (`5/9 -> 8/9` on `compact_signature` helper-dependent, replicating across `run_codec` `+2/3` and `protocol_fsm` `+1/3`, vs `+0.0 pp` on `full_manual` and `+0.0 pp` on decoys).
     - On fresh disjoint `val` with the exact same frozen recipe and rule, that gain did not replicate: `decision_choice_correct` on `(compact_signature, helper_dependent)` was `2/9 -> 2/9 (+0.0 pp)`, and the frozen interaction rule scored `-1.45` net utility (`win_recall = 0.0%`, `loss_recall = 55.0%`), losing to `never_enable` (`0.0`), `exposure_only` (`+0.4`), and `always_enable` (`+1.8`).
  3. **Cheap-Summary Sanity Audit (`cheap_summary`, ~63-64 tokens total, 0s adaptation):**
     - Across all 6 families (`18` helper-dependent problems), `ordinary_named_fn` with `cheap_summary` achieved **`9/18 (50.0%)` verified solves** and **`16/18 (88.9%)` next-decision accuracy**, outperforming `score_and_input_alias` under `compact_signature` (**`4/18 (22.2%)` verified solves**, **`10/18 (55.6%)` next-decision accuracy**).
  4. **Scope of Conclusion:** These results establish **that this single-row self-distillation recipe did not pay on these six development tasks** on `Qwen3-4B-Instruct-2507`; they do **not** claim that a single input row inherently lacks representational capacity.

## Run Receipts & Whole-Run GPU Lease Audit

| Split | Families (Problems x Exposures = Cells) | Pre-Call Isolation | Verdict | GPU Lease Audit | Artifact |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `train` (`DEV_PROBLEMS`) | `run_codec`, `interval_algebra`, `protocol_fsm` (`12 x 3 = 36`) | `36/36` exact (`max_abs_diff = 0.0`) | `RUNG2_CONTEXT_SCARCE_NOT_EARNED` | `2,348` polls @ `0.5s`, `0` intrusions, `1538.3s` | `rung2_context_scarce_train_qwen3_4b_20261128/train_receipt.json` |
| `val` (`DEV_VAL_PROBLEMS`, frozen) | `version_semver`, `calendar_business`, `expr_rpn_vm` (`12 x 3 = 36`) | `36/36` exact (`max_abs_diff = 0.0`) | `RUNG2_CONTEXT_SCARCE_NOT_EARNED` | `2,102` polls @ `0.5s`, `0` intrusions, `1375.4s` | `rung2_context_scarce_val_qwen3_4b_20261128/val_receipt.json` |

## Switch-Visible Context Distillation Telemetry (Frozen Recipe)

Frozen hyperparameters (`train` and `val` identical): `setup_steps=45`, `lr_out=0.012`, `lr_in=0.025`, `weight_decay=0.005`, `kl_weight=2.0`, `ce_weight=0.5`, `retain_kl_weight=0.3`, `sel_weight=0.5`, `T=1.0`, `7` switch-visible helper-only rows (`6` compact + `1` full-manual retain; zero problem statements or hidden tests). Equal spend and bit-exact backbone/other-row invariance verified on all 6 helpers (`equal_spend=True`, `invariance=True`).

| Split | Helper | `score_only` Post-KL | `score_and_input` Post-KL | Retain KL (`si`) | `||delta_out||_2` | `||delta_in||_2` | Setup Time (`so` / `si`) |
| :--- | :--- | :--- | :--- | :--- | ---: | ---: | :--- |
| `train` | `advance_rle_block` | `1.057 -> 1.057` | `1.057 -> 0.300` | `0.412 -> 0.292` | `3.04` | `9.86` | `50.8s / 106.2s` |
| `train` | `apply_weighted_span` | `0.744 -> 0.744` | `0.744 -> 0.082` | `0.117 -> 0.023` | `2.63` | `8.89` | `39.6s / 80.3s` |
| `train` | `step_frame_parser` | `1.383 -> 1.383` | `1.383 -> 0.212` | `0.033 -> 0.011` | `4.13` | `11.33` | `45.5s / 94.5s` |
| `val` | `parse_semver_key` | `1.462 -> 1.462` | `1.462 -> 1.255` | `0.119 -> 0.122` | `2.59` | `9.93` | `38.2s / 76.9s` |
| `val` | `shift_business_day` | `1.020 -> 1.020` | `1.020 -> 0.191` | `0.515 -> 0.210` | `2.89` | `10.21` | `42.4s / 87.1s` |
| `val` | `eval_safe_op` | `1.243 -> 1.243` | `1.243 -> 1.202` | `0.211 -> 0.173` | `4.06` | `9.93` | `38.5s / 78.2s` |

## 2x2 + Cheap-Summary Matrix (Verified Solves / Next-Decision Accuracy)

Every alias comparison holds the exact same `shared_delta_out` fixed and toggles only `delta_in` (`0` vs adapted) after the identical forced first call (`pre_call_max_abs_diff == 0.0`).

### `train` (`DEV_PROBLEMS`, 3 families)

| Exposure Tier (~Tokens) | Subset | `n` | `score_only` Pass (Dec) | `score_and_input` Pass (Dec) | `ordinary_named_fn` Pass (Dec) | Joint-Only / Score-Only Solves | Mean `d_margin` |
| :--- | :--- | ---: | :--- | :--- | :--- | :--- | ---: |
| `full_manual` (`~390`) | Helper-dependent | 9 | `2/9` (`9/9`) | `4/9` (`9/9`) | `5/9` (`9/9`) | `2 / 0` | `+0.041` |
| `full_manual` (`~390`) | Irrelevant decoy | 3 | `2/3` (`0/3`) | `2/3` (`0/3`) | `2/3` (`0/3`) | `1 / 1` | `+0.067` |
| `compact_signature` (`~20`) | Helper-dependent | 9 | `2/9` (`5/9`) | `2/9` (`8/9`) | `2/9` (`5/9`) | **`0 / 0`** | `+0.346` |
| `compact_signature` (`~20`) | Irrelevant decoy | 3 | `3/3` (`0/3`) | `3/3` (`0/3`) | `2/3` (`0/3`) | `0 / 0` | `+0.049` |
| `cheap_summary` (`~63`) | Helper-dependent | 9 | `5/9` (`9/9`) | `6/9` (`9/9`) | **`6/9` (`9/9`)** | `1 / 0` | `+0.019` |
| `cheap_summary` (`~63`) | Irrelevant decoy | 3 | `2/3` (`0/3`) | `1/3` (`0/3`) | `2/3` (`0/3`) | `0 / 1` | `+0.054` |

### Fresh Disjoint `val` (`DEV_VAL_PROBLEMS`, 3 families, frozen recipe)

| Exposure Tier (~Tokens) | Subset | `n` | `score_only` Pass (Dec) | `score_and_input` Pass (Dec) | `ordinary_named_fn` Pass (Dec) | Joint-Only / Score-Only Solves | Mean `d_margin` |
| :--- | :--- | ---: | :--- | :--- | :--- | :--- | ---: |
| `full_manual` (`~355`) | Helper-dependent | 9 | `3/9` (`7/9`) | `3/9` (`7/9`) | `5/9` (`8/9`) | `0 / 0` | `-0.089` |
| `full_manual` (`~355`) | Irrelevant decoy | 3 | `1/3` (`2/3`) | `3/3` (`2/3`) | `2/3` (`2/3`) | `2 / 0` | `+0.018` |
| `compact_signature` (`~19`) | Helper-dependent | 9 | `3/9` (`2/9`) | `2/9` (`2/9`) | `2/9` (`2/9`) | **`0 / 1`** | `+0.069` |
| `compact_signature` (`~19`) | Irrelevant decoy | 3 | `1/3` (`2/3`) | `3/3` (`2/3`) | `2/3` (`2/3`) | `2 / 0` | `+0.009` |
| `cheap_summary` (`~64`) | Helper-dependent | 9 | `3/9` (`7/9`) | `2/9` (`7/9`) | **`3/9` (`7/9`)** | `0 / 1` | `-0.048` |
| `cheap_summary` (`~64`) | Irrelevant decoy | 3 | `2/3` (`1/3`) | `1/3` (`1/3`) | `2/3` (`2/3`) | `0 / 1` | `+0.002` |

## Per-Family Breakdown (Helper-Dependent Problems Only, `n=3`/family)

| Split | Family | `compact` `SO` Pass (Dec) | `compact` `SI` Pass (Dec) | `compact` Joint-Only / Score-Only | `full` `SO` / `SI` / `ORD` Pass | `cheap_summary` `ORD` Pass (Dec) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `train` | `run_codec` | `0/3` (`1/3`) | `0/3` (`3/3`) | `0 / 0` | `0/3` / `0/3` / `1/3` | `1/3` (`3/3`) |
| `train` | `interval_algebra` | `2/3` (`3/3`) | `2/3` (`3/3`) | `0 / 0` | `0/3` / `2/3` / `2/3` | `3/3` (`3/3`) |
| `train` | `protocol_fsm` | `0/3` (`1/3`) | `0/3` (`2/3`) | `0 / 0` | `2/3` / `2/3` / `2/3` | `2/3` (`3/3`) |
| `val` | `version_semver` | `0/3` (`0/3`) | `0/3` (`0/3`) | `0 / 0` | `1/3` / `1/3` / `0/3` | `0/3` (`2/3`) |
| `val` | `calendar_business` | `2/3` (`2/3`) | `1/3` (`2/3`) | `0 / 1` | `1/3` / `1/3` / `3/3` | `1/3` (`2/3`) |
| `val` | `expr_rpn_vm` | `1/3` (`0/3`) | `1/3` (`0/3`) | `0 / 0` | `1/3` / `1/3` / `2/3` | `2/3` (`3/3`) |

## Mechanistic Observations

1. **Real but incomplete transfer on `train`:** On `run_codec` and `protocol_fsm`, the distilled `E_in[<H0>]` shifted post-call continuations away from wrong return types (`if res == "literal":` / `h_sum += res`) toward tuple unpacking (`i, length, total = res`, `val, cnt, ih = res; if cnt <= 0:`, `state, buf = res`), lifting controlled next-decision accuracy by `+33.3 pp` (`rle_01` `+0.380`, `rle_03` `+1.425`, `fsm_02` `+0.491`). However, field ordering and exact boundary rules remained too noisy to turn any `compact_signature` miss into a verified pass (`0/9` joint-only solves).
2. **Failure to generalize on fresh disjoint `val`:** Under the frozen recipe (`lr_in=0.025`, `45` steps, unnormalized `||delta_in||_2 ~ 10`), `parse_semver_key` (`1.462 -> 1.255`) and `eval_safe_op` (`1.243 -> 1.202`) showed minimal distillation KL reduction, produced `0/9` joint-only solves and `+0.0 pp` next-decision gain on helper-dependent `compact_signature` tasks, and regressed `cal_02` (`SI` emitted undefined `day(...)` instead of repeating `<H0>(...)`). Meanwhile, the `val` decoy passes (`sem_04`, `vm_04`) reflected greedy trajectory perturbation rather than helper semantics, causing the frozen interaction predictor to score `-1.45` (`win_recall = 0.0%`).
3. **Cheap retained summary outperforms this recipe across both splits:** Retaining a ~63-token summary (`~44` tokens over the bare signature, zero setup time) yielded `9/18` verified solves and `16/18` next-decision accuracy on `ordinary_named_fn` vs `4/18` verified solves and `10/18` next-decision accuracy for `score_and_input_alias` under `compact_signature` (`~80-106s` distillation per helper).
4. **Harness hardening retained in repo:** Also patched `build_stage2_paired_installation_items` so finishing an unsuccessful attempt sooner never produces positive realized utility, and added the 4th Stage 2 baseline (`setup_cost_vs_remaining_budget`) alongside `always_install`, `never_install`, and `simple_helper_length` with the 60% win/loss recall thresholds enforced.
5. **Stopping decision:** Per protocol, we stop on development data with **no new Rung 2 or Rung 3 claim**. Holdout remains **`SEALED`** and Rung 4 remains **`LOCKED_PENDING_RUNG3_WIN`**.
