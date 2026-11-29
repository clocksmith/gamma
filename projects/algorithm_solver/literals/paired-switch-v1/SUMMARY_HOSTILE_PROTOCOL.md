# BITS Summary-Hostile Norm-Capped Helper-Row Experiment (`paired-switch-summary-hostile-v1`)

**Status:** Separate development experiment recorded prior to GPU execution.  
**Relationship to frozen `paired-switch-v1`:** Keeps `PROTOCOL.md` and `rung3_contract.json` unchanged; all summary-hostile code, fresh families, and contracts are pinned as a distinct experiment (`paired-switch-summary-hostile-v1`) in `summary_hostile_contract.json`.  
**Holdout Status:** `SEALED` (never opened or loaded).  
**Rung 4 Status:** `LOCKED_PENDING_RUNG3_WIN`.

## Experimental Question

Prior development runs (`CONTEXT_SCARCE_RUNG2_RECEIPT_20261128.md` and `fresh_capped_dev_20261128/README.md`) showed that on short-return helpers, an ordinary named helper with a ~40–64 token summary matched or beat single-row input adaptation at much lower wall-clock cost, while uncapped input updates grew to `||delta_in||_2 ~ 10`.

This separate development experiment tests **one** frozen GPU run on **three fresh summary-hostile helper families** (high return-tuple arity, multi-branch status codes, and bitmask flags where a `<= 60`-token live summary risks dropping decision-critical branches) with a frozen hard L2 norm cap on `delta_in` (`max_delta_in_norm = 0.50`, independent gradient clipping, and cosine LR decay).

## Pinned Fresh Families (Strictly Disjoint from All Prior & Peer Dev Families)

Zero overlap with the 6 spent `paired-switch-v1` families (`run_codec`, `interval_algebra`, `protocol_fsm`, `version_semver`, `calendar_business`, `expr_rpn_vm`) and zero overlap with the 3 peer `bits/fresh-capped-row-dev` families (`seat_apportionment`, `musical_triad_inversions`, `square_tile_symmetries`). Zero sealed holdout inputs are used.

1. `ledger_settlement` (`reconcile_wire_entry`): 3 helper-dependent (`led_01_batch_clearing_audit`, `led_02_two_window_retry_settlement`, `led_03_dual_corridor_reconcile`) + 1 decoy (`led_04_coin_change_ways_decoy`).
2. `packet_router_acl` (`evaluate_acl_hop`): 3 helper-dependent (`acl_01_flow_billing_and_alerts`, `acl_02_ingress_egress_pipeline`, `acl_03_failover_router_audit`) + 1 decoy (`acl_04_shortest_path_hops_decoy`).
3. `grid_drone_dispatch` (`step_drone_mission`): 3 helper-dependent (`drn_01_mission_score_and_faults`, `drn_02_two_leg_relay_dispatch`, `drn_03_dual_route_selector`) + 1 decoy (`drn_04_longest_increasing_subseq_decoy`).

## Frozen Model, Four Controls, and Equal Total Wall-Clock Time

- **Model:** `/home/x/models/hf/Qwen/Qwen3-4B-Instruct-2507-cdbee75f` (`bfloat16`, ROCm GPU on `jupiter`, reserved slot `--reserved-token-id 151670`).
- **GPU Exclusivity:** Whole-run `agent-bus` lease (`jupiter-gpu` + `jupiter`) plus OS-level `ExclusiveGpuLease` (`fcntl.flock` + continuous `rocm-smi --showpids` watchdog; fails closed on any mid-run foreign compute intrusion).
- **Teacher & Summary Rules:** Teacher context distillation uses ONLY the switch-visible full manual (zero hand-authored summaries, zero problem statements, zero hidden test cases). The ordinary helper summary is generated live at switch time by the same model (`<= 60` tokens) and billed to the ordinary arm's wall-clock budget.
- **Frozen Optimization Recipe:** `setup_steps = 24`, `lr_out = 0.012`, `lr_in = 0.0025`, `weight_decay = 0.005`, `kl_weight = 2.0`, `ce_weight = 0.5`, `retain_kl_weight = 0.3`, `sel_weight = 0.5`, `distill_temperature = 1.0`, hard L2 projection `max_delta_in_norm = 0.50`, `separate_grad_clip = True`, `use_cosine_lr = True`.
- **Two Phases in One Frozen GPU Run (`run-step1-summary-hostile`):**
  - **Step 1a (Matched Single Forced-Call Causal Isolation):** Forces the identical first helper call and operands on all 12 problems, evaluating all four compact/summary arms (`score_and_input_alias`, `copied_out_input_disabled` sharing the exact `delta_out` from `score_and_input_alias` with `delta_in = None`, independently fitted `score_only_independent`, and `ordinary_named_fn` with live `<= 60`-token generated summary) plus `ordinary_named_fn(full_manual)` ceiling. Enforces bit-exact `pre_call_max_abs_diff == 0.0` on 100% of cells.
  - **Step 1b (Equal Total Wall-Clock Budget — `240.0s` per family per arm):** Evaluates all four arms across all 3 helper-dependent problems per family (up to 3 verifier-guided attempts per problem, greedy attempt 0, `max_new_tokens = 384`, `verifier_timeout = 2.0s`), charging EVERY arm identically:
    1. `ordinary_named_fn`: cold resident model setup + shared prefix prefill + live `<= 60`-token summary generation + forced-call generation/retries + verification.
    2. `score_only_alias`: cold resident model setup + shared prefix prefill + distillation corpus build + independent output-only fit + forced-call generation/retries + verification.
    3. `score_and_input_alias`: cold resident model setup + shared prefix prefill + distillation corpus build + norm-capped joint fit + forced-call generation/retries + verification.
    4. `copied_out_input_disabled`: exact copied `delta_out` from `score_and_input_alias` with `delta_in = None` (verifying identical `delta_out_sha256` and bit-exact `pre_call_max_abs_diff == 0.0`), independently charged the exact same cold resident model setup + shared prefix prefill + distillation corpus build + full joint fit wall time + forced-call generation/retries + verification.
  - Every timeout or budget exhaustion stays in the denominator as `solved = False`.

## Fail-Closed Decision Rules (Development Only)

1. **Park on Step 1a (`PARK_ON_DEV_STEP1A_NO_CAUSAL_WIN`):** If `score_and_input_alias` fails to achieve strictly positive net verified solves over `copied_out_input_disabled` replicated across `>= 2` fresh families (or fails to beat `score_only_independent`, or violates `pre_call_max_abs_diff == 0.0` or `max_delta_in_norm`), park single-row installation on dev.
2. **Park on Step 1a vs Summary (`PARK_ON_DEV_STEP1A_SUMMARY_BEATS_JOINT`):** If `ordinary_named_fn` with live `<= 60`-token generated summary achieves strictly more verified solves than `score_and_input_alias`, park on dev.
3. **Park on Step 1b Equal-Time Budget (`PARK_ON_DEV_STEP1B_BUDGET_LOSS`):** If at equal `240.0s/family` total wall-clock budget `score_and_input_alias` fails to beat BOTH `score_only_alias` and `copied_out_input_disabled` AND match/beat `ordinary_named_fn` across `>= 2` fresh families (or violates copied-output isolation), park on dev.
4. **Conditional Gate (`PROCEED_TO_RUNG2_PREDICTOR_ONLY`):** Passing both Step 1a and Step 1b earns ONLY authorization to fit and test a switch-time predictor on separate future families (Rung 2). It does NOT earn Rung 3, does NOT open the sealed holdout, and keeps Rung 4 locked.
