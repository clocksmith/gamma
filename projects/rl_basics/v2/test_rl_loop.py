"""CPU unit tests for projects/rl_basics/v2/rl_loop.py (no downloads or GPU required)."""
import sys
import unittest
from pathlib import Path

import torch

V2_DIR = Path(__file__).resolve().parent
if str(V2_DIR) not in sys.path:
    sys.path.insert(0, str(V2_DIR))

from rl_loop import (  # noqa: E402
    MemoryFloorExceeded,
    check_memory_floor,
    compute_filtered_sft_loss,
    compute_group_advantages,
    compute_grpo_loss,
    extract_completion_code,
    extract_mbpp_signature,
    gather_token_logps,
    grade_python_candidate,
    hash_records,
    paired_task_bootstrap_ci,
    run_synthetic_cpu_smoke,
    schulman_k3_kl,
    unbiased_pass_at_k,
)


class RlBasicsV2Tests(unittest.TestCase):
    def test_group_advantages_skip_zero_variance(self):
        rewards = torch.tensor([
            [1.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
            [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        ])
        adv, active, zero_var_frac = compute_group_advantages(rewards)
        self.assertEqual(active.tolist(), [True, False, False])
        self.assertAlmostEqual(zero_var_frac, 2.0 / 3.0, places=6)
        torch.testing.assert_close(adv[1], torch.zeros(8))
        torch.testing.assert_close(adv[2], torch.zeros(8))
        self.assertGreater(adv[0, 0].item(), 0.0)
        self.assertLess(adv[0, 1].item(), 0.0)

    def test_schulman_k3_kl_properties(self):
        ref = torch.tensor([-1.5, -2.0, -0.3])
        loss_eq = schulman_k3_kl(ref, ref)
        torch.testing.assert_close(loss_eq, torch.zeros_like(ref))
        for shift in (-0.8, 0.4, 1.2):
            pi = ref + shift
            kl = schulman_k3_kl(pi, ref)
            self.assertTrue(bool((kl > 0).all()))

    def test_prompt_token_loss_masking_zero_grad_both_arms(self):
        torch.manual_seed(0)
        batch, seq_len, vocab = 4, 7, 11
        prompt_len = 3
        token_ids = torch.randint(0, vocab, (batch, seq_len))
        mask = torch.zeros(batch, seq_len - 1, dtype=torch.float32)
        mask[:, prompt_len - 1 :] = 1.0

        logits_base = torch.randn(batch, seq_len, vocab)
        with torch.no_grad():
            log_ref = gather_token_logps(logits_base, token_ids)

        for arm in ("grpo", "filtered_sft"):
            logits = logits_base.clone().requires_grad_(True)
            log_pi = gather_token_logps(logits, token_ids)
            if arm == "grpo":
                adv = torch.tensor([1.0, -1.0, 0.5, -0.5])
                loss, _, _ = compute_grpo_loss(log_pi, log_ref, mask, adv, kl_beta=0.04)
            else:
                rewards = torch.tensor([1.0, 0.0, 1.0, 0.0])
                loss, _, _, active = compute_filtered_sft_loss(log_pi, log_ref, mask, rewards, kl_beta=0.04)
                self.assertGreater(active, 0)
            loss.backward()
            # Target positions 0..prompt_len-2 correspond to prompt-to-prompt predictions and must have 0 grad.
            torch.testing.assert_close(logits.grad[:, : prompt_len - 1, :], torch.zeros(batch, prompt_len - 1, vocab))
            self.assertGreater(logits.grad[:, prompt_len - 1 : -1, :].abs().sum().item(), 0.0)

    def test_matched_k3_kl_when_advantages_zero(self):
        logits = torch.tensor([[[0.2, 1.0, -0.5], [1.1, -0.2, 0.3], [0.0, 0.5, 0.5]]], requires_grad=True)
        tokens = torch.tensor([[0, 1, 2]])
        ref_logits = torch.zeros_like(logits)
        log_pi = gather_token_logps(logits, tokens)
        log_ref = gather_token_logps(ref_logits, tokens)
        mask = torch.tensor([[1.0, 1.0]])
        adv = torch.tensor([0.0])
        total, pg, kl = compute_grpo_loss(log_pi, log_ref, mask, adv, kl_beta=0.04)
        self.assertAlmostEqual(float(pg.item()), 0.0, places=6)
        self.assertAlmostEqual(float(total.detach().item()), 0.04 * float(kl.item()), places=6)

    def test_token_level_normalization_vs_length_bias(self):
        # Short completion (1 tok) vs long completion (3 toks) with identical per-token logp and adv=+1:
        # Dr. GRPO token-level normalization yields equal loss weights per token, independent of completion length.
        log_pi = torch.tensor([[-1.0, 0.0, 0.0], [-1.0, -1.0, -1.0]])
        mask = torch.tensor([[1.0, 0.0, 0.0], [1.0, 1.0, 1.0]])
        adv = torch.tensor([1.0, 1.0])
        total, _, _ = compute_grpo_loss(log_pi, log_pi.detach(), mask, adv, kl_beta=0.0)
        self.assertAlmostEqual(float(total.item()), 1.0, places=6)

    def test_extract_mbpp_signature_multi_def_helper(self):
        code = (
            "import math\n"
            "def _helper_square(x):\n"
            "    return x * x\n\n"
            "def solve_distance(a, b=2):\n"
            "    return math.sqrt(_helper_square(a) + _helper_square(b))\n"
        )
        tests = ["assert solve_distance(3, 4) == 5.0"]
        entry, sig = extract_mbpp_signature(code, tests)
        self.assertEqual(entry, "solve_distance")
        self.assertIn("import math", sig)
        self.assertIn("def solve_distance(a, b=2):", sig)
        self.assertNotIn("assert", sig)
        self.assertNotIn("_helper_square(a)", sig)

    def test_grader_blocks_exit_timeout_and_passes_valid(self):
        tests = ["assert add_one(4) == 5", "assert add_one(-1) == 0"]
        ok = grade_python_candidate("def add_one(x):\n    return x + 1\n", tests, entry_name="add_one", timeout_s=3.0)
        self.assertTrue(ok.passed)
        self.assertEqual(ok.reward, 1.0)

        wrong = grade_python_candidate("def add_one(x):\n    return x + 2\n", tests, entry_name="add_one", timeout_s=3.0)
        self.assertFalse(wrong.passed)
        self.assertEqual(wrong.reward, 0.0)

        for trap in ("import sys; sys.exit(0)", "import os; os._exit(0)", "print('PASS_SENTINEL')"):
            res = grade_python_candidate(trap, tests, entry_name="add_one", timeout_s=3.0)
            self.assertFalse(res.passed, trap)
            self.assertEqual(res.reward, 0.0)

        hang = grade_python_candidate("def add_one(x):\n    while True: pass\n", tests, entry_name="add_one", timeout_s=0.4)
        self.assertFalse(hang.passed)
        self.assertEqual(hang.reward, 0.0)

        bad_syntax = grade_python_candidate("def add_one(:\n", tests, entry_name="add_one", timeout_s=3.0)
        self.assertFalse(bad_syntax.passed)

    def test_memory_floor_guard(self):
        self.assertEqual(check_memory_floor(12.0, available_gib=12.5), 12.5)
        with self.assertRaises(MemoryFloorExceeded):
            check_memory_floor(12.0, available_gib=11.9)

    def test_eval_metrics_and_code_extractor(self):
        self.assertAlmostEqual(unbiased_pass_at_k(16, 0, 8), 0.0)
        self.assertAlmostEqual(unbiased_pass_at_k(16, 16, 8), 1.0)
        self.assertGreater(unbiased_pass_at_k(16, 1, 8), 0.45)
        mean_d, lo, hi = paired_task_bootstrap_ci([0.0] * 20, [1.0] * 20, iters=500, seed=1)
        self.assertAlmostEqual(mean_d, 1.0)
        self.assertAlmostEqual(lo, 1.0)
        self.assertAlmostEqual(hi, 1.0)
        self.assertEqual(extract_completion_code("```python\nreturn 1\n```"), "return 1")
        self.assertEqual(len(hash_records([{"a": 1}, {"b": 2}])), 64)

    def test_synthetic_cpu_smoke_both_arms(self):
        for arm in ("grpo", "filtered_sft"):
            res = run_synthetic_cpu_smoke(arm=arm, steps=3, seed=7)
            self.assertEqual(len(res["history"]), 3)
            self.assertTrue(any(row["did_step"] for row in res["history"]))
            for row in res["history"]:
                self.assertFalse(torch.isnan(torch.tensor(row["loss"])))


if __name__ == "__main__":
    unittest.main()
