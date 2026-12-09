# RL Basics v2 (Orin / Base / Matched-KL)

Single-file educational comparison of **Online Filtered SFT** versus **1-step on-policy GRPO** (`rl_loop.py`) designed for Orin CUDA (`Qwen/Qwen3.5-0.8B-Base`) while preserving v1's frozen Jupiter ROCm files unchanged.

## Plain-Words Intuition
- **SFT**: Train next-token cross-entropy on fixed curated solutions.
- **Online Filtered SFT**: Generate your own 8 candidate answers from the current model, keep only the ones that pass hidden unit tests, and run SFT on those passing tokens (with the same KL anchor to Base).
- **GRPO**: Compare all 8 candidates in a group simultaneously—push passing candidates above average up and failing candidates below average down, using only the same token-level $k_3$ KL anchor (no external reward model and no teacher distillation).
- **Contrast with Teacher Distillation**: Teacher distillation transfers knowledge from a larger teacher model's outputs or logits; both arms here train strictly from the student's own verified rollouts.

## Current State (CPU-Only Phase 1 Complete)
- `rl_loop.py` and `test_rl_loop.py` are implemented and verified on CPU (`10` unit tests covering `std == 0` group skipping, non-negative $k_3$ KL, prompt-token zero-gradient masking for both arms, Dr. GRPO token-level normalization, AST MBPP signature extraction, `sys.exit(0)` / `os._exit(0)` sentinel grader traps, 12 GiB memory-floor enforcement, and end-to-end synthetic CPU training for both arms).
- **Zero Hugging Face weights or datasets have been downloaded, and zero GPU runs have executed.**

## CPU Verification Commands
```bash
cd /Users/xyz/deco/gamma
.venv/bin/python -m py_compile projects/rl_basics/v2/rl_loop.py projects/rl_basics/v2/test_rl_loop.py
.venv/bin/python -B -m unittest -v projects/rl_basics/v2/test_rl_loop.py
.venv/bin/python projects/rl_basics/v2/rl_loop.py --cpu-smoke --arm grpo
.venv/bin/python projects/rl_basics/v2/rl_loop.py --cpu-smoke --arm filtered_sft
```
