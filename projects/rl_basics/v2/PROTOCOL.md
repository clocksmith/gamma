# Experimental Protocol v2: GRPO vs. Online Filtered SFT on Orin (DRAFT)

Status: **DRAFT — awaiting Hugging Face download and Orin GPU execution authorization before SHA-256 freeze.**
Scope note: Preserves `projects/rl_basics/` v1 (`PROTOCOL.md` / `train.py` for Jupiter ROCm) unchanged; addresses six design fixes for Orin CUDA execution.

## 1. Question & Null-Result Honesty
Does a single-file, 1-step on-policy GRPO run improve Python coding accuracy on strictly held-out HumanEval (`164` tasks) relative to:
1. Unchanged Base weights, and
2. Matched-rollout Online Filtered SFT (self-generated passing completions only, same $k_3$ KL penalty).

If GRPO does not beat Online Filtered SFT, report that null result plainly.

## 2. Pinned Model & LoRA Configuration
- **Model ID**: `Qwen/Qwen3.5-0.8B-Base` (exact Hugging Face Hub commit SHA to be recorded in `v2/MODEL.revision` upon approved download).
- **Completion mode**: Raw Python completion (Base checkpoint; avoids `<think>` reasoning-token exhaustion).
- **LoRA**: `r=8`, `lora_alpha=16`, `lora_dropout=0.0`, **`target_modules="all-linear"`** (covers Qwen 3.5 hybrid Gated DeltaNet + attention projections), `bfloat16` weights.
- **Optimizer**: AdamW, `lr=2e-5`, `weight_decay=0.0`.

## 3. Datasets & Prompt Contract
- **Training pool (public, zero teacher outputs)**: All splits of `google-research-datasets/mbpp` (`sanitized`, `427` total tasks -> `377` train / `50` internal dev), hashed canonically via `hash_records()` into `v2/DATA.sha256` before any GPU step.
- **MBPP signature extraction**: `extract_mbpp_signature(code, test_list)` parses `test_list` AST to identify the tested entry-point function and prepends only top-level imports and `def <name>(...):` (never leaking assertions or body logic).
- **Held-out evaluation**: `openai/openai_humaneval` (`164` tasks), strictly excluded from all training/tuning.

## 4. Rollouts, Grader & Matched Objective
- **Sampling**: `G = 8` completions per prompt, `temperature = 0.8`, `top_p = 1.0`, `top_k = 0`, `max_new_tokens = 256`, matched total rollouts drawn across GRPO and Online Filtered SFT.
- **Grader**: On Linux Orin, delegates to `projects/rl_basics/grader.py` (`/usr/bin/bwrap --unshare-all`, `libseccomp.so.2`, `/usr/bin/prlimit`, 10 s timeout, 512 MiB limit) and fails closed if unavailable. Elsewhere uses disposable `TemporaryDirectory` subprocess isolation + per-run sentinel token (`PASS_SENTINEL_*`) emitted only after all hidden assertions pass (`sys.exit(0)` / `os._exit(0)` score `0.0`).
- **GRPO arm (`mu = 1` pure on-policy)**:
  - Group-normalized binary advantages $(r_i - \mu) / (\sigma + \epsilon)$, skipping $\sigma = 0$ groups cleanly.
  - Prompt tokens masked (`grad == 0`); **Dr. GRPO token-level batch normalization** ($\sum \text{loss} / \sum \text{completion\_mask}$) with zero dead PPO clipping.
  - Non-negative Schulman $k_3$ KL penalty ($\exp(\Delta) - \Delta - 1$, $\Delta = \log p_{\text{ref}} - \log p_\pi$) with $\beta = 0.04$.
- **Online Filtered SFT arm (matched control)**:
  - Samples $G = 8$ completions from the **current policy** each step, filters to passing completions ($r = 1$), and optimizes completion NLL plus the **exact same $k_3$ KL penalty ($\beta = 0.04$)** under identical token-level normalization.
- **Seeds**: 3 training seeds (`42`, `43`, `44`) plus deterministic greedy Base evaluation.

## 5. Evaluation & Statistical Plan
- Evaluate HumanEval (`164` tasks) only after each arm completes:
  - Greedy `pass@1` (`temperature = 0.0`),
  - Unbiased `pass@8` estimated from `n = 16` independent samples at `temperature = 0.8`.
- Report per-seed scores, seed mean/SD, and **paired task-level bootstrap 95% CIs (`10,000` resamples)** across the 164 HumanEval tasks, plus training reward curves, `zero_var_frac`, KL divergence, mean completion length, optimizer steps, and wall-clock time.

## 6. Orin Co-Tenancy & Safety Guards
Orin (`61 GiB` unified RAM) concurrently hosts live `reploid-qwen35b-orin` (`~19.2 GB RSS`) and `bee-orin-split-024` (`~5.1 GB RSS`) with `~33 GiB` available:
1. **Memory floor**: `configure_cuda_memory_cap(0.45)` + pre-step `check_memory_floor(12.0)` aborts training cleanly if host available RAM drops below `12.0 GiB`.
2. **Serving priority**: Check agent-bus ownership of Orin Reploid services before any GPU run; pause training during any Pi Phase 2b or qualification window.
3. **Co-tenancy telemetry**: Log active Reploid serving processes and `available_gib` via `[run-contract]` on every step so server latency impact during concurrent training is never conflated with standalone throughput.
