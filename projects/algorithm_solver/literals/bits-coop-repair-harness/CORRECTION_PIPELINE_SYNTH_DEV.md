# Correction Alongside Frozen `786c09d1c` Receipt (`pipeline_synth_dev`)

Date: 2026-11-29 (UTC)
Frozen receipt preserved untouched: [`option_b_dev_audit_receipt.json`](option_b_dev_audit_receipt.json), [`SHA256SUMS-OPTION-B-SCORER-FREEZE`](SHA256SUMS-OPTION-B-SCORER-FREEZE).
Reproducible `128/128` fixed CPU baseline: [`pipeline_synth_fixed_128_baseline.py`](pipeline_synth_fixed_128_baseline.py), [`pipeline_synth_fixed_128_receipt.json`](pipeline_synth_fixed_128_receipt.json).

---

## Correction Summary

1. **Zero Remaining Solve-Rate Headroom on `pipeline_synth_dev`:**
   - The `66/128 -> 126/128` (`51.6% -> 98.4%`) delta reported in [`OPTION_B_FREEZE_SPEC.md`](OPTION_B_FREEZE_SPEC.md) compared two handwritten encoders (`typed_direct_op_operands_20b` vs `coupled_joint_5x16_upper_bound`) rather than measuring headroom above the strongest fixed CPU encoder.
   - Note also that the committed frozen receipt [`option_b_dev_audit_receipt.json`](option_b_dev_audit_receipt.json) already recorded `"has_genuine_room_to_improve": false` (`0.9844 < 0.99`).
   - Using ONLY the public repair rules, the identical `sym_5x16_wire24b` channel (`20` payload bits in `3` serialized bytes), the unchanged `OptionBCoupled16bJointCodecReceiver`, and the `60 s` wall-clock budget (charging `0.47 s` up front for indexing the `65,536` public coupled rules), [`pipeline_synth_fixed_128_baseline.py`](pipeline_synth_fixed_128_baseline.py) achieves:
     - **`128 / 128` (`100.0%`)** on `trace_disambiguated`
     - **`16 / 16` (`100.0%`)** on `b_unaided_sanity`
     - **`1.49 s` total wall time** (`0.47 s` index setup + `1.02 s` sender/receiver/verifier) out of `60.0 s`, `0` budget-exhausted cases, `0` late completions, `0` noncanonical rejections.
   - Remaining solve-rate headroom over the strongest tested fixed encoder on `pipeline_synth_dev` is therefore **`0.0 pp`**.

2. **Narrow Scope of the `pipeline_synth_dev` Rung 2 Gate:**
   - The `pipeline_synth_dev` Rung 2 gate checked for an explicit `SELF_CONTAINED_SPEC:` marker in Receiver B's instructions. That verifies the utility accounting (`evaluate_rung2_channel_gate_utility`), **not** predicting when communication helps on unfamiliar families.

3. **What Remains Valid and Retained from `786c09d1c`:**
   - The constructive executable **`4,096 / 4,096` (`>= 12`-bit minimum)** pairwise-incompatibility proof under one identical B view.
   - Exact `$2^{20}$` codeword / `3`-serialized-byte wire accounting and noncanonical rejection (`channels.py`).
   - Late-completion deadline enforcement and controlled-clock regression tests (`budget_runner.py`, `test_hardened_harness.py`).
   - `pipeline_synth_dev` + `FixedIndexed128Sender` are retained strictly as a **CPU regression & fixed-code achievability baseline**, NOT as evidence of headroom for learned communication.
   - Independent sealed holdout authoring remains deferred until the new asymmetric development family (`asymmetric_context_dev`) demonstrates genuine headroom above the strongest fixed public-rule encoder under identical tools and budget.
