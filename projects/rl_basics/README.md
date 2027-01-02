# RL basics

The loop is ordinary: sample eight answers, grade them, then change which answers the model is more likely to write. The comparison asks how much the reward-weighted step buys over keeping only good answers.

**SFT:** predict the next token in examples you want the model to imitate. **Filtered SFT here:** generate your own examples, keep only the ones that pass, and do SFT on those. **Distillation:** train a student from another model's outputs or probabilities. There is no external teacher in this run. **GRPO here:** within the eight answers, push above-average answers up and below-average answers down, with a small penalty for drifting from the starting checkpoint.

## Current evidence

CPU validation: 5 math tests passed. The final isolated grader passed all 120 MBPP and 164 HumanEval reference solutions, plus probes for print-only answers, early exit, time limits, blocked network and host files, and blocked process creation. An earlier grader rejected six references; the final grader preserves regex-match truthiness and loads only public HumanEval prompt helpers. No tasks were dropped.

No trained results, plot or GPU smoke have been recorded. Jupiter’s Doe GPU timing lock is held by the serving workload. The shared Gamma environment was left unchanged. Do not interpret an empty results directory as a zero score. See PROTOCOL.md, DATA.sha256 and MODEL.revision for frozen inputs.

## Reproduce

Run inside this directory from the separate Jupiter clone, using Gamma's existing interpreter. Only PEFT is an added library if absent; snapshot package versions before running and check that the installed Transformers build supports Qwen3.5. The entry point takes Jupiter’s existing Doe GPU timing lock nonblocking, before any GPU calls. It exits without running if the lock is held.

    PY=/home/x/deco/gamma/.venv/bin/python

On Jupiter, the system Python symlink moved to 3.14 but Gamma's existing wheels are for 3.13. This scratch-only fallback reuses those same wheels for CPU validation:

    PY=/home/x/.local/share/uv/python/cpython-3.13.15-linux-x86_64-gnu/bin/python3.13
    export PYTHONPATH=/home/x/deco/gamma/.venv/lib/python3.13/site-packages
    DATA=/home/x/deco-scratch/rl-basics-data
    "$PY" -B -m unittest -v test_train
    "$PY" -B preflight.py --data "$DATA"

For training, the existing Gamma ROCm environment has Qwen3.5 support (Transformers 5.13.1 plus PEFT 0.19.1). The nominal Gamma environment's Transformers 4.57.6 does not. Use the existing ROCm environment if approved, with the pinned model provisioned and an exclusive GPU window:

    unset PYTHONPATH
    PY=/home/x/deco/gamma/.venv_rocm/bin/python
    HF_HUB_OFFLINE=1 "$PY" -B train.py --arm grpo --seed 17 --smoke --data "$DATA" --output /tmp/rl-basics-smoke.jsonl

After explicit approval, run each combination of base, grpo and sft with seeds 17, 29 and 43, omitting --smoke and using a fresh JSONL path per combination. Archive the output, environment identity and timing receipts alongside the results summary.

Sources: google-research-datasets/mbpp sanitized/train at 4bb6404fdc6cacfda99d4ac4205087b89d32030c; openai/openai_humaneval test at 7dce6050a7d6d172f3cc5c32aa97f52fa1a2e544.

When all nine full receipts exist, run `python report.py RECEIPTS OUTPUT` to generate `summary.json` and `pass-rates.svg`.

## v2 (Orin CUDA / Base / Matched-KL)

See [v2/README.md](v2/README.md) and [v2/PROTOCOL.md](v2/PROTOCOL.doc.jsonl) for the Orin-guarded `Qwen/Qwen3.5-0.8B-Base` loop (`rl_loop.py`) with `mu=1` token-normalized GRPO, matched $k_3$ KL on Online Filtered SFT, AST MBPP signature extraction, and a 12 GiB available-memory floor alongside live Orin Reploid services.

## Cross-lane accounting

`rl_basics` v1 and v2 stay binary-reward educational loops (no teacher, no shaped rewards). When expanding RL comparisons to multi-arm or shaped-reward synthesis lanes, follow the dual-ledger discovery/deployment accounting and anti-reward-hacking rules in [cross_lane_hybrid_contract.v1.json](../distillation/cross_lane_hybrid_contract.v1.json).
