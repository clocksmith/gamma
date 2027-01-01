# Hardened Cooperative-Repair Evaluator Harness (`bits-coop-repair-harness`)

Status: **CPU-verified enforcement harness on public `v2` regression ONLY (`$0` GPU spend, `jupiter` parked, zero fresh sealed holdout families generated prior to claim selection).**

## Relationship to Preserved Benchmarks

- **`bits-coop-repair-v1`** (`a27d2822b`): Preserved untouched; GPU cap = `0` (zero headroom against `typed_fact_set_20b` + receiver-visible `task_id`).
- **`bits-coop-repair-v2`** (`b0fc1fc65`): Preserved bit-exact (`10/10` `SHA256SUMS-V2-CPU-FREEZE`, `5/5` CPU tests PASS) as a **public CPU isolation regression**, NOT a sealed holdout (`47/48` distinct rendered pre-message receiver views overall, `23/24` in holdout, reused 4-program candidate sets per family).
- **This directory (`bits-coop-repair-harness`)**: Enforcement-grade evaluator fixing every measurement, baseline, isolation, shuffle, budget, and statistical gap before any fresh sealed family generation or GPU allocation.

## What This Harness Enforces in Code

1. **Serialized-byte wire accounting & pinned canonical channels ([`channels.py`](channels.py)):**
   - Every arm is pinned to one `ChannelSpec`.
   - Wire cost is derived strictly from `len(wire_bytes) * 8` after canonical verification; sender-declared bit/byte costs are never accepted.
   - Noncanonical packets (wrong byte length, wrong channel header tag, non-zero trailing padding bits, out-of-range symbols, non-ASCII/NUL text) are rejected and counted as `FAIL` in the full denominator.
   - Comparative reporting states **"same 24-bit cap"** unless measured serialized byte lengths actually match across arms, and outputs an explicit **accuracy vs measured wire bits** table.
2. **Matched hard arm horizons ([`budget_runner.py`](budget_runner.py)):**
   - Enforces `ArmBudget(max_total_wall_s, max_verifier_calls, max_total_wire_bits, max_retries_per_case, setup_seconds_charged)`.
   - Charges setup, sender inference, retries, receiver inference, and executable verification against the same horizon; exhausted cases fail as `BUDGET_EXHAUSTED_*` in the full denominator.
3. **Rendered-prompt isolation, per-case session reset, and label-independent dispatch ([`prompt_isolation.py`](prompt_isolation.py)):**
   - Operates on concrete rendered prompt strings (`render_sender_prompt`, `render_receiver_prompt`) with automated leak assertions directly on the rendered text.
   - Calls `reset_session()` before every single sender and receiver call, verified by `run_stateless_session_canary` (catching hidden stateful order channels).
   - Randomizes dispatch order from `dispatch_seed` independently of task labels.
4. **Dual shuffle controls without ever dropping collisions ([`shuffle_controls.py`](shuffle_controls.py)):**
   - Runs **both** `unconditional_within_context_permutation` (25% chance baseline on balanced 4-way strata, `dropped_items = 0`) and separately labeled `changed_payload_stress_test` (maximum-derangement permutation achieving exact `min(n, 2*(n - max_freq))` changed payloads — e.g., `2/4` on a `3:1` collision `[A, A, A, B]` — with exact coverage, unavoidable collision count, whole-panel pass rate, and changed-subset pass rate reported together).
5. **Honest non-strawman baselines + frozen pretrained interface ([`baselines.py`](baselines.py)):**
   - `SilenceBaseline` (`0` wire bits): receiver-only floor.
   - `DevPredicateCodec` (`16` measured wire bits, `exec=False`): 12-bit universal diagnostic predicates with receiver weights fitted strictly on `dev` (refuses holdout tasks during fit).
   - `CompactTypedWitnessAST` (`24` measured wire bits, `exec=False`): 20-bit structured trace witness matched against universal candidate AST diffs (dev-fitted).
   - `CompactTypedWitnessExec` (`24` measured wire bits, `exec=True`): 20-bit structured trace witness matched via blind AST-derived generic boundary probes in a sandbox (explicitly enforces `AllowedTools(allow_candidate_exec=True)`).
   - `FrozenPretrainedSymbolSender` / `FrozenPretrainedSymbolReceiver`: pluggable pretrained-model interface pinned to fixed symbol IDs (`SYM_0..SYM_{A-1}`), verified on CPU via a deterministic local stub (zero weight downloads).
   - `OraclePositiveControlPair` (`sym_1x4_wire8b`, `2` payload bits / `8` measured wire bits): explicitly flagged `is_positive_control_non_deployable = True` (reproduces `96/96` on public `v2` holdout, confirming neither 24-bit packet is needed on a 4-choice fixture).
6. **Statistical & Rung 2 / Rung 3 / Rung 4 gates ([`budget_runner.py`](budget_runner.py), [`rung4_locked_harness.py`](rung4_locked_harness.py)):**
   - Reports per-family and per-seed breakdowns; refuses decisive CI verdicts when `family_cluster_count < 12` (flags `INSUFFICIENT_CLUSTERS_FOR_DECISIVE_CI` on 6 clusters).
   - Enforces either a single locked `primary_arity` or Holm-Bonferroni correction across multiple arities.
   - Rung 2 channel gating must beat both `always_channel` and `never_channel` on realized net utility.
   - Rung 4 reassignment (`fixed_vocab` vs `public_shorthand_in_context` vs `direct_token_meaning_revision`) stays fail-closed (`Rung4LockedError`) until a verified Rung 3 fixed-channel win exists, and requires beating both controls under identical wire-bit + verifier budgets.

## Option B Scorer, Primary Channel, and Comparison Freeze

Option B (unseen compositional and parameterized executable repair synthesis in `20` payload bits / `3` serialized bytes) is frozen on CPU prior to independent holdout authoring:
- Freeze specification & config: [`OPTION_B_FREEZE_SPEC.md`](OPTION_B_FREEZE_SPEC.doc.jsonl), [`option_b_freeze_config.json`](option_b_freeze_config.json), [`SHA256SUMS-OPTION-B-SCORER-FREEZE`](SHA256SUMS-OPTION-B-SCORER-FREEZE).
- Primary channel: `sym_5x16_wire24b` (`5 x 16`-way symbols = `20` payload bits + `4`-bit pinned tag = `3` bytes).
- Secondary comparison: `sym_4x32_wire24b` (`4 x 32`-way symbols = `20` payload bits + `4`-bit pinned tag = `3` bytes).
- Development families & CPU audits:
  - `pipeline_synth_dev` (retained CPU regression + `128/128` fixed baseline showing `0.0 pp` remaining headroom): [`option_b_dev_family.py`](option_b_dev_family.py), [`option_b_baselines.py`](option_b_baselines.py), [`pipeline_synth_fixed_128_baseline.py`](pipeline_synth_fixed_128_baseline.py), [`CORRECTION_PIPELINE_SYNTH_DEV.md`](CORRECTION_PIPELINE_SYNTH_DEV.doc.jsonl).
  - `asymmetric_context_dev` (ONLY B sees surrounding code, A sees 12 publicly agreed diagnostic inputs + 4 runtime calls, verifier tests 26 strictly fresh unseen inputs; strongest fixed 20-bit public-diagnostic fingerprint comparator frozen BEFORE holdout authoring): [`OPTION_B_ASYMMETRIC_COMPARATOR_FREEZE.md`](OPTION_B_ASYMMETRIC_COMPARATOR_FREEZE.doc.jsonl), [`SHA256SUMS-OPTION-B-ASYMMETRIC-COMPARATOR-FREEZE`](SHA256SUMS-OPTION-B-ASYMMETRIC-COMPARATOR-FREEZE), [`option_b_asymmetric_dev.py`](option_b_asymmetric_dev.py), [`option_b_asymmetric_baselines.py`](option_b_asymmetric_baselines.py), [`run_asymmetric_dev_audit.py`](run_asymmetric_dev_audit.py), [`ASYMMETRIC_DEV_REPORT.md`](ASYMMETRIC_DEV_REPORT.doc.jsonl), [`asymmetric_dev_audit_receipt.json`](asymmetric_dev_audit_receipt.json), plus dev search-policy & offline failure-mode ablation [`ASYMMETRIC_SEARCH_POLICY_ABLATION.md`](ASYMMETRIC_SEARCH_POLICY_ABLATION.doc.jsonl) ([`SHA256SUMS-OPTION-B-ASYMMETRIC-ABLATION-AUDIT`](SHA256SUMS-OPTION-B-ASYMMETRIC-ABLATION-AUDIT)).

## CPU Verification

```bash
cd projects/algorithm_solver/literals/bits-coop-repair-harness
shasum -a 256 -c SHA256SUMS-OPTION-B-SCORER-FREEZE
shasum -a 256 -c SHA256SUMS-OPTION-B-ASYMMETRIC-COMPARATOR-FREEZE
shasum -a 256 -c SHA256SUMS-OPTION-B-ASYMMETRIC-ABLATION-AUDIT
python3 test_hardened_harness.py
python3 test_option_b.py
python3 test_asymmetric_dev.py
python3 test_asymmetric_search_policy_ablation.py
python3 pipeline_synth_fixed_128_baseline.py
python3 run_asymmetric_dev_audit.py
```
