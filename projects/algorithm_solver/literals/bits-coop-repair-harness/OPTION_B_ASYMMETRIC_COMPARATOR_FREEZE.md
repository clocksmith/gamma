# Option B Asymmetric Comparator Freeze (`asymmetric_context_dev`)

Date: 2026-11-30 (UTC)
Status: **FROZEN ON CPU BEFORE INDEPENDENT SEALED HOLDOUT AUTHORING (`$0` GPU spend; `jupiter` parked; zero sealed holdout families authored).**
Integrity manifests:
- Frozen Option B scorer (untouched, `14/14` verified): [`SHA256SUMS-OPTION-B-SCORER-FREEZE`](SHA256SUMS-OPTION-B-SCORER-FREEZE)
- Frozen asymmetric comparator & public dev audit (`7/7` verified): [`SHA256SUMS-OPTION-B-ASYMMETRIC-COMPARATOR-FREEZE`](SHA256SUMS-OPTION-B-ASYMMETRIC-COMPARATOR-FREEZE)

---

## 1. Purpose of This Freeze

Following the `pipeline_synth_dev` zero-headroom correction ([`CORRECTION_PIPELINE_SYNTH_DEV.md`](CORRECTION_PIPELINE_SYNTH_DEV.md)), we constructed the asymmetric Option B development family (`asymmetric_context_dev`) where Sender A sees only black-box diagnostic outputs, Receiver B sees the surrounding code, and the verifier executes strictly fresh inputs.

Before authoring any fresh sealed holdout families, we stress-tested and now **freeze** the strongest deployable fixed comparator on `asymmetric_context_dev`: a **20-bit fingerprint of expected outputs on 12 publicly agreed diagnostic inputs** (`PUBLIC_DIAGNOSTIC_INPUTS`, strictly separate from `FRESH_VERIFIER_INPUTS`), simulated at Receiver B using ONLY B's visible surrounding code under the unmodified reset-charged `60 s` budget (`budget_runner.py`).

---

## 2. Frozen Comparator Specification

- **Channel (Primary & Secondary Parity Verified):**
  - Primary: `sym_5x16_wire24b` (`5 x 16`-way symbols = `20` payload bits + `4`-bit pinned tag = `3` serialized bytes = `24` wire bits).
  - Secondary: `sym_4x32_wire24b` (`4 x 32`-way symbols = `20` payload bits + `4`-bit pinned tag = `3` serialized bytes = `24` wire bits); verified bit-exact score parity in [`test_asymmetric_dev.py`](test_asymmetric_dev.py).
- **Sender (`FixedPublicDiagFingerprint20bSender`):**
  - Reads ONLY the `12` expected outputs on `PUBLIC_DIAGNOSTIC_INPUTS` from Sender A's rendered `FAILING_TRACE`.
  - Computes canonical 64-bit SplitMix64 rolling hash (`fingerprint_public_outputs_20b`) truncated to `20` bits.
  - Zero access to Receiver B's surrounding code, verifier inputs, or evaluation answers.
- **Receiver (`FixedPublicDiagFingerprint20bReceiver`):**
  - Reads ONLY Receiver B's rendered surrounding module (`_pre_transform`, buggy `_mid_core`, `_post_transform`), the prompt-declared `PUBLIC_DIAGNOSTIC_INPUTS`, and the `20`-bit wire fingerprint.
  - Zero evaluation answers, zero verifier inputs, explicit `reset_session()` every case (passes `run_stateless_session_canary`), and strict `AllowedTools(allow_candidate_exec=True)` enforcement.
  - Evaluates plausible repairs hierarchically by edit distance from `buggy_mid` in vectorized `int64`/`uint64` NumPy (verified 100% bit-exact with pure Python across `800` random repairs across all 8 contexts in `test_asymmetric_dev.py`), checking `tools.remaining_wall_s() <= 0.0` before every chunk:
    1. `fixed_public_diag_fp20_1site`: Exhaustive Tier 1 (`1,341` 1-site repairs).
    2. `fixed_public_diag_fp20_1_2site`: Exhaustive Tier 1 (`1,341`) + Exhaustive Tier 2 (`341,379` 2-site repairs).
    3. **`fixed_public_diag_fp20_1_2_3site` (Frozen Strongest Fixed Comparator):** Exhaustive Tier 1 (`1,341`) + Exhaustive Tier 2 (`341,379`) + Bounded deterministic strided Tier 3 (`3,072` coprime-strided `(g, c)` pairs x `255` non-buggy `b` settings = `783,360` 3-site repairs; up to `1,126,080` repairs searched per case).
  - Collects ALL matching repairs inside the matched tier and submits the deterministic midpoint match `matches[len(matches) // 2]`.

---

## 3. Frozen Public Development Receipt Summary

Source receipt: [`asymmetric_dev_audit_receipt.json`](asymmetric_dev_audit_receipt.json) (see [`ASYMMETRIC_DEV_REPORT.md`](ASYMMETRIC_DEV_REPORT.md) for full tables):

- **Strongest frozen fixed comparator (`fixed_public_diag_fp20_1_2_3site`):**
  - **Score:** **`67/128` (`52.3%`)** — `1_site: 31/32 (96.9%)`, `2_site: 30/32 (93.8%)`, `3_site: 6/64 (9.4%)`.
  - **Budget:** `50.63 s / 60.0 s` charged wall time (including all `128` resets, sender, receiver, and fresh verifier calls), `128 / 200` verifier calls, `24.0` wire bits (`20` payload bits / `3` bytes), `0` wall aborts, `0` budget-exhausted cases, `0` late-completion rejections.
  - **Candidates searched:** **`68,195,232` total** (`532,775.2` mean/case; min `1,341`, max `1,126,080`).
  - **Match multiplicity:** `64/128` (`50.0%`) unique match, **`40/128` (`31.2%`) multiple matches** (mean `7.20` when multiple, max `23`), `24/128` (`18.8%`) zero matches.
  - **Collision origins:** `27/128` (`21.1%`) behavioral equivalence on `PUBLIC_DIAGNOSTIC_INPUTS` (`196` extra), **`39/128` (`30.5%`) pure 20-bit fingerprint hash collisions** (`89` extra, including **`17/64` = `26.6%` false Tier-2 hijacks** on 3-site tasks).
  - **Dual shuffle controls (`0` drops):** unconditional `5.5%` (`45.36 s`, `0` exhaust); changed-payload stress `0.0%` (`47.67 s`, `100.0%` coverage, `0` unavoidable collisions, `0` exhaust).
- **Harness-capacity lookup check ONLY (`asymmetric_slepian_wolf_5x16_positive_control`, non-deployable):** `128/128` (`100.0%`) in `24.0` wire bits (`0.05 s`), confirming 3 serialized bytes can carry the answer under the asymmetric prompt boundary. This is NOT a deployable codec or learned result.
- **Remaining room to improve:** **`+47.7 pp`** on `asymmetric_context_dev` (`52.3%` frozen fixed comparator vs `100.0%` harness-capacity check). Both **learned Rung 2** and **learned Rung 3** remain open pending independent sealed holdout authoring and subsequent evaluation.

---

## 4. Verification Commands

```bash
cd projects/algorithm_solver/literals/bits-coop-repair-harness
shasum -a 256 -c SHA256SUMS-OPTION-B-SCORER-FREEZE
shasum -a 256 -c SHA256SUMS-OPTION-B-ASYMMETRIC-COMPARATOR-FREEZE
python3 test_hardened_harness.py
python3 test_option_b.py
python3 test_asymmetric_dev.py
python3 run_asymmetric_dev_audit.py
```
