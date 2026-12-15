# ST13-C Stage 1 Kill-Gate Verdict: FAIL (Retired; Blind Split Remains Sealed)

**Verdict:** `ST13-C` **failed** pre-registered Stage 1 qualification ([`PLAN-ST13C.md`](PLAN-ST13C.md), frozen at commit `6f9232bbf`).
**Action taken:** Stage 2 (`bhl_wave`, `bhl_real`, `lora_xs_i8`, `vera_i8`, `boft_i8`) was **not** launched. `st13c-blind-SEALED.json` (`sha256: cb0ba2978870700c12186bc290d5c07c5081a394543f917ae7b2dff620d9dc9a`) remains unopened on Mars, uncopied to Jupiter, and permanently sealed. **Self-Transform remains at Rung 2.**

## 1. Complete Stage 1 Dev Results (Mars Independent Grader)

Executed on Jupiter (`st13c_s1`, exit code `0`, 6 CPU threads, whole-model start/end SHA-256 unchanged at `db5164e8ccda3779561ba5ad76cc63f262c00b8a346c5c282b3c816ffe896a3b`). Graded independently on Mars via [`grade_st13c.py`](grade_st13c.py) against Mars-only `st13c-dev-keys.json` (`a6efeae8...`):

| Arm | Payload | Exact / 128 | Pct | `ud_pos` (/32) | `massive_disjoint` (/32) | `rpn_vm` (/32) | `bind_swap` (/32, pairs) | Kept / 15 | Epoch NLL (`e1 -> e2 -> e3`) | Last-Epoch Tok Acc |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| `base` | 0 B | **1 / 128** | 0.78% | 1 / 32 | 0 / 32 | 0 / 32 | 0 / 32 (0/16) | 15 / 15 | — | — |
| `4shot` | 0 B | **20 / 128** | 15.62% | 5 / 32 | 0 / 32 | 4 / 32 | 11 / 32 (1/16) | 15 / 15 | — | — |
| `lora_r1_i8` | 15,744 B | **11 / 128** | 8.59% | 8 / 32 | 0 / 32 | 0 / 32 | 3 / 32 (0/16) | 14 / 15 (`-keep-11`) | `1.410 -> 0.673 -> 0.538` | 85.20% |
| `lora_r4_2b` | 15,744 B | **27 / 128** | 21.09% | 8 / 32 | 0 / 32 | 13 / 32 | 6 / 32 (1/16) | **15 / 15** | `0.923 -> 0.522 -> 0.407` | 88.18% |
| `lora_r32_fp32` | 2,015,232 B | **38 / 128** | 29.69% | 13 / 32 | **0 / 32** | 16 / 32 | 9 / 32 (1/16) | **13 / 15 (`-keep-06,-11`)** | `1.168 -> 0.408 -> 0.289` | 91.47% |

All five arms restored FP32 weights, BF16 weights, and post-undo factual logits bit-for-bit (`replay_sha == base_probes_sha == 1d71fc86783e4a2802809948aee26ff880505c4f451467cbce625623786b307d`, `orig_bf16_bytes = 19,464,192 B`, `active_fp32_working_bytes = 38,928,384 B`).

## 2. Gate-by-Gate Audit (`PLAN-ST13C.md`)

1. **Gate 1 (`base < 25/128` and `4shot < 64/128`):** **PASS** (`base = 1/128`, `4shot = 20/128`).
2. **Gate 2 (`lora_r32_fp32 >= 64/128` and `15/15` factual retention):** **FAIL** (`38/128` missed by 26 items; `13/15` lost `keep-06` and `keep-11`).
3. **Gate 3 (`lora_r32_fp32` beats BOTH `lora_r1_i8` and `lora_r4_2b` by `>= +12/128`):** **FAIL** (`38 - 11 = +27` over `lora_r1_i8`, but `38 - 27 = +11` over `lora_r4_2b`, missing `+12` by 1 item).

## 3. Fitted Rank & Norm Diagnostics

| Arm | `eff_rank` (`L7k, L13k, L15v, L23v, L14gate`) | `rel_frob%` (`L7k, L13k, L15v, L23v, L14gate`) | Retention Logit RMS |
|---|---|---|---:|
| `lora_r1_i8` | `1.00, 1.00, 1.00, 1.00, 1.00` | `7.46%, 7.58%, 8.17%, 12.88%, 5.58%` | 4.992 |
| `lora_r4_2b` | `3.05, 3.16, 2.54, 2.19, 2.15` | `6.95%, 6.41%, 8.62%, 13.49%, 5.84%` | 2.417 |
| `lora_r32_fp32` | `9.08, 12.10, 2.37, 1.33, 3.40` | `4.48%, 5.67%, 10.21%, 22.04%, 5.78%` | 3.728 |

## 4. Scientific Takeaways

1. **Equal-byte rank-4 2-bit LoRA (`15,744 B`) was surprisingly competitive:** Converged cleanly without 2-bit STE divergence (`0.923 -> 0.522 -> 0.407`, `88.2%` train token acc), gained `+16` exact items over equal-byte `lora_r1_i8` (`11 -> 27`, jumping `0 -> 13/32` on `rpn_vm`), captured `71%` of `lora_r32_fp32`'s exact matches (`27/38`), and beat `lora_r32_fp32` on factual retention (`15/15` vs `13/15`) at `128x` smaller payload.
2. **Even on Inkling's broadest-spectrum sites, value projections stayed low-rank under 96-step SFT:** While `lora_r32_fp32` genuinely used higher effective rank at recurrent `k_proj` (`9.1` at `L7`, `12.1` at `L13`), `L15 v_proj` (`2.37`) and `L23 v_proj` (`1.33`) collapsed to low rank while inflating `L23 v_proj` to `22.04%` relative Frobenius norm—driving collateral drift on `keep-06` and `keep-11`.
3. **Sample-count floor across `ST12-01` and `ST13-C`:** Both 96-step `N=256` CPU SFT runs hit the same wall (`slot_calls`: `r4=37 vs r32=46`, `+9`, 14/15 retention; `ST13-C`: `r4_2b=27 vs r32=38`, `+11`, 13/15 retention; `massive_disjoint = 0/32` at 4 shots/intent). Establishing a genuine `>= +20` equal-byte LoRA bottleneck on live Inkling likely requires either a stronger multi-thousand-step high-rank specialist teacher (rather than 96-step CPU SFT from 256 examples) or retiring the equal-byte generation accuracy claim in favor of verified Rung-2 findings.

## 5. Evidence Digests (SHA-256)

- `base-preds.json`: `38a8784d71a13cd1a4f92f736a396a4ded24819ab156408846a9c213658ad6c1` (`gen_sha`: `83d35915...`)
- `4shot-preds.json`: `440b923de3f1f03a5daa2c0659a2b15c4058537d31c318c894f3b99511182b60` (`gen_sha`: `e320807e...`)
- `lora_r1_i8-preds.json`: `b8105076be524b1a6909279454b572ad10e3e414776805212ab5cf468941660f` (`gen_sha`: `1c789311...`)
- `lora_r4_2b-preds.json`: `32861a16f3831a28cc11a4c9d75668fe3ff24a265943d0ab561a478b54faa460` (`gen_sha`: `7899b701...`)
- `lora_r32_fp32-preds.json`: `2357ca4495ebb8706de29f50fccfb8c916c1eaf3609aa5062e862afa60f3fc83` (`gen_sha`: `d8cba5c1...`)
- `base-summary.json`: `21fbe01ee8014312a70b5c8cfce52305b9f6c255a39474390fd364ea60629f08`
- `4shot-summary.json`: `53ad4e0a3352a5187d8b8d1fa682bf7be9c2609b91ff6a4e2ede8fbc2d50e0f4`
- `lora_r1_i8-summary.json`: `339a6faee1254056289cac95aee368614a18b634a6ad981df09e50d7fb333a0b`
- `lora_r4_2b-summary.json`: `d9587194d50d762fa49194cbbd957a27746cdf481ff7f0063c75b2d6842946e8`
- `lora_r32_fp32-summary.json`: `d625595250356bf383081887fac009c7774eafae3498f0db3c47dccc0137e415`
- `st13c-blind-SEALED.json` (permanently unopened): `cb0ba2978870700c12186bc290d5c07c5081a394543f917ae7b2dff620d9dc9a`
