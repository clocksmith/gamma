# ST13-B Stage 1 Early-Stop Retirement Receipt

**Status:** Retired on 2026-12-15 under pre-registered Stage 1 Kill Gate Criterion #1 (`base < 25/128`).
**Sealed blind split:** `st13b-blind-SEALED.json` (`sha256: ef19dec8b6cbc1275484b3f217ad245935d9dc23c5ec8d396817d9f67da6ddb0`) remains unopened, uncopied to Jupiter, and permanently sealed.
**Superseded by:** [`st13c/PLAN-ST13C.md`](st13c/PLAN-ST13C.md) (replaces zero-shot-solved `dsl_calc` with unseen custom-ISA stack-VM compiler `rpn_vm`).

## 1. Measured Stage 1 Headroom Results (Mars Independent Grader)

Graded on Mars against Mars-only `st13b-dev-keys.json` (`f9f74c49...`) via `grade_st13b.py`:

| Arm | Exact / 128 | Pct | `ud_pos` (/32) | `massive_disjoint` (/32) | `dsl_calc` (/32) | `bind_swap` (/32, pairs) | Factual Retention (`changed`) | `gen_sha` |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `base` | **31 / 128** | 24.22% | 0 / 32 | 0 / 32 | **31 / 32** | 0 / 32 (0/16) | 0 | `87446e22...` |
| `4shot` | **49 / 128** | 38.28% | 8 / 32 | 0 / 32 | **32 / 32** | 9 / 32 (2/16) | 0 | `d17f974c...` |

## 2. Diagnosis & Decision

1. **Pre-registered kill gate triggered:** `PLAN.md` required `base < 25/128 (< 20%)`. Base Inkling scored `31/128` solely because the `[DSL]` prompt template (`fn(v1,v2)=>{cond?t:f}`) matched standard JavaScript arrow-function ternary syntax (`31/32` zero-shot, `32/32` 4-shot).
2. **Other three skills passed headroom cleanly:** `ud_pos`, `massive_disjoint`, and `bind_swap` scored **`0/96` zero-shot** (`0/32`, `0/32`, `0/32`) and **`17/96` 4-shot** (`8/32`, `0/32`, `9/32`, only `2/16` complete swapped pairs).
3. **Observed step-0 5-site gradient spectrum (`grads0.pt`, 4,314 fit target tokens, `loss0=1.1159`):**
   - `L7 k_proj` (`1024 x 2304`): `norm=0.3655`, `top1=13.0%`, `top4=36.3%`, `top32=80.7%`, `d90=62`, `d99=256`
   - `L13 k_proj` (`1024 x 2304`): `norm=0.4913`, `top1=16.3%`, `top4=39.4%`, `top32=84.6%`, `d90=50`, `d99=222`
   - `L15 v_proj` (`1024 x 2304`): `norm=2.0043`, `top1=55.5%`, `top4=75.5%`, `top32=95.7%`, `d90=14`, `d99=103`
   - `L23 v_proj` (`1024 x 2304`): `norm=0.7840`, `top1=59.8%`, `top4=87.9%`, `top32=98.6%`, `d90=5`, `d99=43`
   - `L14 mlp.gate` (`128 x 2304`): `norm=0.7359`, `top1=40.3%`, `top4=76.1%`, `top32=98.8%`, `d90=9`, `d99=35`
4. **Runner defect caught before spending LoRA compute:** `MultiSiteOverlayTrainer.step_with_vjp` raised `RuntimeError` on step 0 of `lora_r1_i8` because `main()` disabled autograd globally (`torch.set_grad_enabled(False)`). Fixed in `st13c/run_st13c_jupiter.py` with `with t.enable_grad():` and verified via `--self-test` across all 8 trainable arms.

## 3. Evidence Digests (SHA-256)

- `base-preds.json`: `f89473ee582bbe0817151ff9e9bc189fa76ff3373a0bc647073a4f5101747ec3`
- `4shot-preds.json`: `01088228ce664e6b63c2a9f605f85431314cbcf3477e99d9f360e428ceaf700b`
- `base-summary.json`: `394429e1cbb1376b3b04ee143cb1730585cae9f3970b6aa604348e86a5e13799`
- `4shot-summary.json`: `79e058fa857163a72f26790da51fef5ea616d23098660b19093f9f2245fddfde`
- `st13b-blind-SEALED.json` (permanently unopened): `ef19dec8b6cbc1275484b3f217ad245935d9dc23c5ec8d396817d9f67da6ddb0`
