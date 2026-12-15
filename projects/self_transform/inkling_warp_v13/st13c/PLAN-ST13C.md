# ST13-C Prospective Protocol: Quad-Skill Joint Specialization on Inkling 2 Mini (`k_proj` + `v_proj` + `mlp.gate`)

**Status:** Frozen prospectively on 2026-12-15 before any model forward pass on `ST13-C`.
**Supersedes:** `ST13-B` (retired at Stage 1 Gate #1: `base=31/128` because `dsl_calc` was `31/32` zero-shot; see [`../ST13B_RETIRED.md`](../ST13B_RETIRED.md)) and `slot_calls` (`ST12-01` Branch B). Both prior blind splits stay permanently sealed.

## 1. Sites & Strict Equal-Byte Cap (`<= 16,384 B` Total)

Identical 5 high-rank sites guided by Astra's 24-layer `call_sites/TABLES.md` and confirmed by `ST13-B`'s step-0 gradient spectra (`L7/L13 k_proj top1=13-16%, d90=50-62`):
1. `model.layers.7.self_attn.k_proj.linear.weight` (`1024 x 2304`, 3x recurrent) — `3,328 B`
2. `model.layers.13.self_attn.k_proj.linear.weight` (`1024 x 2304`, 3x recurrent) — `3,328 B`
3. `model.layers.15.self_attn.v_proj.linear.weight` (`1024 x 2304`, 3x recurrent) — `3,328 B`
4. `model.layers.23.self_attn.v_proj.linear.weight` (`1024 x 2304`, final output layer) — `3,328 B`
5. `model.layers.14.mlp.gate.weight` (`128 x 2304`, 3x recurrent 128-expert router) — `2,432 B`

- **Total site weights:** `9,732,096` (`orig_bf16 = 19,464,192 B`, `active_fp32_working = 38,928,384 B`).
- **Total BHL bundle size:** `15,984 B <= 16,384 B` (including all 5 headers, Q38 scales, `int8` `r, g`, and SHA-256 trailer; `0 B` backup; `0 B` side index; `0 B` extra runtime matrices).

## 2. Dataset (`MANIFEST.json`, Fresh `ST13C/v1` Split, Zero Overlap with `v12`)

Four orthogonal multi-token generation skills (`64 fit / 32 dev / 48 sealed blind` each = **`256 fit / 128 dev / 192 sealed blind`**):
- `ud_pos`: Document-disjoint sentences from pinned `en_ewt-ud-train.conllu` (`fa6b2c9f...`).
- `massive_disjoint`: 16 strictly unused intents from pinned `massive.tar.gz` (`4cba5faa...`), zero overlap with `slot_calls`'s 32 intents.
- `rpn_vm`: Unseen 2-variable conditional arithmetic specs compiled to a custom postfix stack-VM bytecode ISA (`@1`, `@2`, `#k`, `AD`, `SB`, `ML`, `GT`, `GE`, `LT`, `LE`, `EQ`, `IF`), graded by exact functional execution across all `289` integer pairs in `[-8..8]^2`.
- `bind_swap`: Two-subject non-monotone XOR/parity evidence binding with matched swapped-evidence pairs (16 dev pairs / 24 blind pairs).

Only `st13c-worker-inputs.json` (fit + unlabeled dev prompts) goes to Jupiter. `st13c-dev-keys.json` and `st13c-blind-SEALED.json` stay strictly on Mars.

## 3. Two-Stage Kill Gate

### Stage 1 (Rank-Wall Qualification Gate — runs FIRST)
Arms: `base`, `4shot` (1 fitting example per skill), `lora_r1_i8` (`15,744 B`), `lora_r4_2b` (`15,744 B`), `lora_r32_fp32` (`2,015,232 B` FP32 upper bound).
All trained arms share identical step-0 full-matrix gradients across all 5 sites (`0.1% ||W||_F` seed norm), 96 AdamW updates (3 epochs x 32 batches of 8, 6-step warmup, cosine decay, `wd=0.001`, grad clip `1.0`), full 200,058-way capped vocabulary loss, greedy decoding (`limit=48`), and the 16 factual retention probes.

**Stage 1 pass criteria:**
1. `base < 25/128` (`< 20%`) and `4shot < 64/128` (`< 50%`).
2. `lora_r32_fp32` beats `base` and `4shot` cleanly (`>= 64/128`) and retains all `15/15` originally correct factual probes.
3. `lora_r32_fp32` beats BOTH equal-byte LoRAs (`lora_r1_i8` and `lora_r4_2b`) by **`>= +12` complete items (`>= +9.4 pp`)**, with NLL convergence audited on both equal-byte LoRAs to confirm the gap is a capacity/rank wall rather than optimizer divergence.

### Stage 2 (Equal-Byte `<= 16,384 B` Head-to-Head + Single-Shot Blind Confirmation)
Only if Stage 1 passes:
Arms (identical 5 sites, identical 96 updates, identical `<= 16,384 B` payload cap):
- `bhl_wave` (`15,984 B`, atomic C11 `libbhl_atomic.so`, `0 B` extra RAM/FLOPs, bit-exact BF16 undo, `lr=0.003`).
- `bhl_real` (`15,984 B`, atomic C11 linear-partner ablation, `lr=0.003`).
- `lora_xs_i8` (`15,397 B` + `4.1 MB` frozen SVD mats, `lr=0.0005`).
- `vera_i8` (`15,744 B` + `115 MB` frozen random mats, `lr=0.005`).
- `boft_i8` (`15,744 B` orthogonal butterfly rotations, `lr=0.01`).

**Rung-3 promotion criteria (must hold on the single-shot 192-item sealed blind split after git-committing frozen dev packet SHA-256s):**
1. `bhl_wave` retains `15/15` factual probes and restores all `9,732,096` original FP32 & BF16 words bit-for-bit (`0 B` backup, `0 B` side index) plus exact factual logits (`replay_sha == base_probes`, `int32` bit-equal).
2. `bhl_wave` beats `base`, `4shot`, `lora_r1_i8`, `lora_r4_2b`, and `boft_i8` cleanly on blind complete items, AND beats or matches (`within <= 3/192`) `vera_i8` and `lora_xs_i8` while eliminating their `4.1-115 MB` extra runtime matrices and extra inference FLOPs.
3. Separate nonlinear claim: claim a nonlinear `wave` advantage ONLY if `bhl_wave` strictly beats linear `bhl_real` on blind complete items; otherwise attribute any win honestly to full-rank reversible lifting.
