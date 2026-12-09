"""Single-file v2 RL post-training loop (GRPO vs Online Filtered SFT) with Orin guards."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
import os
import platform
import random
import resource
import secrets
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[3]
PARENT_DIR = Path(__file__).resolve().parent.parent

DEFAULT_MODEL_ID = "Qwen/Qwen3.5-0.8B-Base"
DEFAULT_MIN_AVAILABLE_GIB = 12.0
DEFAULT_KL_BETA = 0.04
DEFAULT_CLIP_EPS = 0.0  # Pure 1-step on-policy (mu = 1): no dead clipping branch.


class MemoryFloorExceeded(RuntimeError):
    """Raised when host available memory falls below the serving-safety floor."""


class SandboxUnavailableError(RuntimeError):
    """Raised when fail-closed sandbox requirements are not met."""


@dataclass(frozen=True)
class GradeResult:
    passed: bool
    reward: float
    reason: str
    backend: str


def hash_records(records: Iterable[dict]) -> str:
    """Compute canonical SHA-256 over deterministic JSON lines of a dataset split."""
    hasher = hashlib.sha256()
    for row in records:
        line = json.dumps(row, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
        hasher.update(line.encode("utf-8"))
        hasher.update(b"\n")
    return hasher.hexdigest()


def extract_mbpp_signature(code: str, test_list: Sequence[str]) -> tuple[str, str]:
    """Extract tested entry-point function name and signature from MBPP without leaking tests."""
    tree = ast.parse(code)
    imports: list[str] = []
    defs: dict[str, ast.FunctionDef | ast.AsyncFunctionDef] = {}
    ordered_defs: list[str] = []

    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            imports.append(ast.unparse(node))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            defs[node.name] = node
            ordered_defs.append(node.name)

    if not defs:
        raise ValueError("No top-level function definitions found in MBPP code")

    called_names: list[str] = []
    for assertion in test_list:
        try:
            test_tree = ast.parse(assertion)
        except SyntaxError:
            continue
        for sub in ast.walk(test_tree):
            if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name):
                called_names.append(sub.func.id)

    entry_name = next((n for n in called_names if n in defs), ordered_defs[-1])
    fn_node = defs[entry_name]
    args_src = ast.unparse(fn_node.args)
    prefix = "async def " if isinstance(fn_node, ast.AsyncFunctionDef) else "def "
    ret = f" -> {ast.unparse(fn_node.returns)}" if fn_node.returns is not None else ""
    header = f"{prefix}{entry_name}({args_src}){ret}:"
    parts = [*imports, header] if imports else [header]
    return entry_name, "\n".join(parts)


def format_mbpp_prompt(text: str, signature_block: str) -> str:
    """Format an MBPP-sanitized prompt for Base-model Python completion."""
    return (
        "# Write Python code solving the task below using the exact signature.\n"
        f"# Task: {text.strip()}\n"
        f"{signature_block}\n"
    )


def format_humaneval_prompt(prompt: str) -> str:
    """Format a HumanEval prompt directly for Base-model completion."""
    return prompt


def extract_completion_code(text: str) -> str:
    """Strip optional outer markdown Python fences without altering inner indentation."""
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if len(lines) >= 2 and lines[0].startswith("```") and lines[-1].strip() == "```":
            return "\n".join(lines[1:-1])
    return text.rstrip()


def detect_sandbox_backend() -> str:
    """Detect whether strict Linux bwrap+seccomp isolation is available."""
    if sys.platform.startswith("linux") and Path("/usr/bin/bwrap").is_file() and Path("/usr/bin/prlimit").is_file():
        return "linux-bwrap-seccomp"
    return "local-subprocess-sentinel"


def grade_python_candidate(
    candidate_code: str,
    hidden_tests: Sequence[str],
    entry_name: str | None = None,
    setup: str = "",
    public_setup: str = "",
    timeout_s: float = 10.0,
    mem_limit_mb: int = 512,
    require_linux_bwrap: bool = False,
) -> GradeResult:
    """Execute candidate Python code against hidden tests with per-run sentinel protection."""
    backend = detect_sandbox_backend()
    if require_linux_bwrap and backend != "linux-bwrap-seccomp":
        raise SandboxUnavailableError("Linux bwrap + prlimit isolation is required but unavailable")

    assertions = "\n".join(hidden_tests) if not isinstance(hidden_tests, str) else hidden_tests
    if backend == "linux-bwrap-seccomp" and entry_name and (PARENT_DIR / "grader.py").is_file():
        if str(PARENT_DIR) not in sys.path:
            sys.path.insert(0, str(PARENT_DIR))
        from grader import grade as bwrap_grade  # noqa: E402

        reason = bwrap_grade(candidate_code, [entry_name], assertions, setup=setup, public_setup=public_setup)
        return GradeResult(passed=(reason == "pass"), reward=1.0 if reason == "pass" else 0.0, reason=reason, backend=backend)

    sentinel = f"PASS_SENTINEL_{secrets.token_hex(16)}"
    runner_src = (
        "import json, resource, sys\n"
        f"cpu_lim = {max(1, int(math.ceil(timeout_s)))}\n"
        "resource.setrlimit(resource.RLIMIT_CPU, (cpu_lim, cpu_lim))\n"
        "payload = json.loads(sys.stdin.read())\n"
        "scope = {'__name__': 'candidate'}\n"
        "if payload['public_setup']:\n"
        "    exec(compile(payload['public_setup'], '<public_setup>', 'exec'), scope)\n"
        "exec(compile(payload['candidate'], '<candidate>', 'exec'), scope)\n"
        "if payload['setup']:\n"
        "    exec(compile(payload['setup'], '<setup>', 'exec'), scope)\n"
        "exec(compile(payload['assertions'], '<hidden_tests>', 'exec'), scope)\n"
        f"sys.stdout.write('\\n{sentinel}\\n')\n"
        "sys.stdout.flush()\n"
    )
    payload = json.dumps({
        "candidate": candidate_code,
        "assertions": assertions,
        "setup": setup,
        "public_setup": public_setup,
    })

    with tempfile.TemporaryDirectory(prefix="rl-basics-grade-") as tmp:
        env = {"PATH": "/usr/bin:/bin", "HOME": tmp, "TMPDIR": tmp, "PYTHONDONTWRITEBYTECODE": "1"}
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "-B", "-S", "-c", runner_src],
                input=payload,
                text=True,
                capture_output=True,
                cwd=tmp,
                env=env,
                timeout=timeout_s,
                start_new_session=True,
            )
        except subprocess.TimeoutExpired:
            return GradeResult(passed=False, reward=0.0, reason="timeout", backend=backend)

    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    passed = proc.returncode == 0 and bool(lines) and lines[-1] == sentinel
    if passed:
        return GradeResult(passed=True, reward=1.0, reason="pass", backend=backend)
    reason = "sentinel_missing_or_exit" if proc.returncode == 0 else "assertion_or_runtime"
    return GradeResult(passed=False, reward=0.0, reason=reason, backend=backend)


def get_available_memory_gib() -> float:
    """Return host available physical RAM in GiB (Linux /proc/meminfo or macOS vm_stat)."""
    meminfo = Path("/proc/meminfo")
    if meminfo.is_file():
        for line in meminfo.read_text().splitlines():
            if line.startswith("MemAvailable:"):
                kb = int(line.split()[1])
                return kb / (1024.0 * 1024.0)
    if sys.platform == "darwin":
        out = subprocess.check_output(["vm_stat"], text=True)
        page_size = 16384 if platform.machine() == "arm64" else 4096
        pages = 0
        for line in out.splitlines():
            if line.startswith(("Pages free:", "Pages inactive:", "Pages speculative:", "Pages purgeable:")):
                val = line.split(":")[1].strip().rstrip(".")
                pages += int(val)
        return (pages * page_size) / (1024.0 ** 3)
    return 0.0


def check_memory_floor(min_available_gib: float = DEFAULT_MIN_AVAILABLE_GIB, available_gib: float | None = None) -> float:
    """Fail closed if host available memory falls below min_available_gib."""
    avail = get_available_memory_gib() if available_gib is None else available_gib
    if avail < min_available_gib:
        raise MemoryFloorExceeded(
            f"Available memory {avail:.2f} GiB is below safety floor {min_available_gib:.2f} GiB"
        )
    return avail


def configure_cuda_memory_cap(fraction: float = 0.45) -> bool:
    """Limit PyTorch per-process CUDA memory allocation share on shared Orin unified RAM."""
    if torch.cuda.is_available() and not getattr(torch.version, "hip", None):
        torch.cuda.set_per_process_memory_fraction(fraction, device=0)
        return True
    return False


def detect_serving_cotenants() -> list[str]:
    """Inspect active Reploid server processes read-only for co-tenancy logging."""
    try:
        out = subprocess.check_output(["ps", "-eo", "pid,rss,args"], text=True)
    except Exception:
        return []
    hits = []
    for line in out.splitlines():
        if "native-node.js" in line and ("reploid" in line or "qwen" in line or "split" in line):
            hits.append(line.strip()[:180])
    return hits


def format_run_contract(
    *,
    run_name: str,
    arm: str,
    model_id: str,
    device: str,
    available_gib: float,
    min_floor_gib: float,
    cotenants: Sequence[str],
) -> str:
    """Format a deterministic telemetry contract line for experiment logs."""
    return (
        f"[run-contract] run_name={run_name} arm={arm} model={model_id} device={device} "
        f"available_gib={available_gib:.2f} floor_gib={min_floor_gib:.2f} cotenants={len(cotenants)}"
    )


def compute_group_advantages(
    rewards: torch.Tensor,
    eps: float = 1e-8,
) -> tuple[torch.Tensor, torch.Tensor, float]:
    """Compute group-normalized advantages (r - mean) / (std + eps), skipping std == 0 groups."""
    single = rewards.dim() == 1
    r = rewards.unsqueeze(0) if single else rewards
    r = r.to(dtype=torch.float32)
    mean = r.mean(dim=-1, keepdim=True)
    std = r.std(dim=-1, unbiased=False, keepdim=True)
    active_group = (std.squeeze(-1) > 0.0)
    adv = torch.where(
        active_group.unsqueeze(-1),
        (r - mean) / (std + eps),
        torch.zeros_like(r),
    )
    zero_var_frac = 1.0 - float(active_group.to(dtype=torch.float32).mean().item())
    if single:
        return adv.squeeze(0), active_group.squeeze(0), zero_var_frac
    return adv, active_group, zero_var_frac


def schulman_k3_kl(log_pi: torch.Tensor, log_ref: torch.Tensor) -> torch.Tensor:
    """Non-negative Schulman k3 KL estimator: exp(log_ref - log_pi) - (log_ref - log_pi) - 1."""
    delta = log_ref.detach() - log_pi
    return torch.expm1(delta) - delta


def gather_token_logps(logits: torch.Tensor, token_ids: torch.Tensor) -> torch.Tensor:
    """Gather next-token log probabilities aligned with targets token_ids[:, 1:]."""
    log_probs = torch.log_softmax(logits[:, :-1, :].float(), dim=-1)
    targets = token_ids[:, 1:].unsqueeze(-1)
    return log_probs.gather(-1, targets).squeeze(-1)


def compute_grpo_loss(
    log_pi: torch.Tensor,
    log_ref: torch.Tensor,
    completion_mask: torch.Tensor,
    advantages: torch.Tensor,
    kl_beta: float = DEFAULT_KL_BETA,
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    """Pure 1-step on-policy Dr. GRPO loss with prompt masking and token-level normalization."""
    mask = completion_mask.to(dtype=log_pi.dtype)
    denom = mask.sum().clamp_min(1.0)
    pg_tokens = -(advantages.unsqueeze(-1).to(dtype=log_pi.dtype) * log_pi)
    kl_tokens = schulman_k3_kl(log_pi, log_ref)
    pg_loss = (pg_tokens * mask).sum() / denom
    kl_loss = (kl_tokens * mask).sum() / denom
    total = pg_loss + kl_beta * kl_loss
    return total, pg_loss.detach(), kl_loss.detach()


def compute_filtered_sft_loss(
    log_pi: torch.Tensor,
    log_ref: torch.Tensor,
    completion_mask: torch.Tensor,
    rewards: torch.Tensor,
    kl_beta: float = DEFAULT_KL_BETA,
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor, int]:
    """Online Filtered SFT on passing completions with matched k3 KL and token normalization."""
    pass_seq = (rewards > 0.5).to(dtype=completion_mask.dtype).unsqueeze(-1)
    mask = completion_mask * pass_seq
    active_tokens = int(mask.sum().item())
    if active_tokens == 0:
        zero = (log_pi * 0.0).sum()
        return zero, zero.detach(), zero.detach(), 0
    denom = mask.sum().clamp_min(1.0)
    nll_tokens = -log_pi
    kl_tokens = schulman_k3_kl(log_pi, log_ref)
    nll_loss = (nll_tokens * mask).sum() / denom
    kl_loss = (kl_tokens * mask).sum() / denom
    total = nll_loss + kl_beta * kl_loss
    return total, nll_loss.detach(), kl_loss.detach(), active_tokens


def unbiased_pass_at_k(n: int, c: int, k: int) -> float:
    """Exact unbiased pass@k estimator: 1 - C(n - c, k) / C(n, k)."""
    if n < k or k <= 0:
        raise ValueError(f"Invalid pass@k arguments: n={n}, c={c}, k={k}")
    if c <= 0:
        return 0.0
    if n - c < k:
        return 1.0
    prob_all_fail = 1.0
    for i in range(k):
        prob_all_fail *= (n - c - i) / (n - i)
    return 1.0 - prob_all_fail


def paired_task_bootstrap_ci(
    scores_a: Sequence[float],
    scores_b: Sequence[float],
    iters: int = 10000,
    seed: int = 42,
) -> tuple[float, float, float]:
    """Return (mean_diff, ci_lo, ci_hi) for scores_b - scores_a via paired task bootstrap."""
    if len(scores_a) != len(scores_b) or not scores_a:
        raise ValueError("Paired score sequences must be non-empty and of equal length")
    n = len(scores_a)
    diffs = [float(b) - float(a) for a, b in zip(scores_a, scores_b)]
    mean_diff = sum(diffs) / n
    rng = random.Random(seed)
    means = []
    for _ in range(iters):
        acc = 0.0
        for _ in range(n):
            acc += diffs[rng.randrange(n)]
        means.append(acc / n)
    means.sort()
    lo = means[int(0.025 * iters)]
    hi = means[min(iters - 1, int(0.975 * iters))]
    return mean_diff, lo, hi


class TinyCausalLM(nn.Module):
    """Minimal pure-PyTorch causal transformer used strictly for offline CPU smoke tests."""

    def __init__(self, vocab_size: int = 16, d_model: int = 24):
        super().__init__()
        self.embed = nn.Embedding(vocab_size, d_model)
        self.proj = nn.Linear(d_model, d_model)
        self.head = nn.Linear(d_model, vocab_size)

    def forward(self, input_ids: torch.Tensor) -> torch.Tensor:
        h = torch.tanh(self.proj(self.embed(input_ids)))
        return self.head(h)


def run_synthetic_cpu_smoke(
    arm: str = "grpo",
    steps: int = 3,
    seed: int = 42,
    kl_beta: float = DEFAULT_KL_BETA,
) -> dict:
    """Exercise sample -> grade -> advantage/filter -> loss -> step on CPU without downloads."""
    if arm not in {"grpo", "filtered_sft"}:
        raise ValueError(f"Unsupported arm: {arm}")
    torch.manual_seed(seed)
    policy = TinyCausalLM()
    ref_model = TinyCausalLM()
    ref_model.load_state_dict(policy.state_dict())
    for p in ref_model.parameters():
        p.requires_grad_(False)
    opt = torch.optim.AdamW(policy.parameters(), lr=1e-2)

    prompt_len = 3
    group_size = 4
    comp_len = 3
    history = []

    for step in range(1, steps + 1):
        prompt = torch.randint(0, 16, (group_size, prompt_len))
        # Generate completions stochastically from current policy.
        seq = prompt
        with torch.no_grad():
            for _ in range(comp_len):
                logits = policy(seq)[:, -1, :]
                probs = torch.softmax(logits, dim=-1)
                nxt = torch.multinomial(probs, num_samples=1)
                seq = torch.cat([seq, nxt], dim=1)

        # Synthetic deterministic verifier: passes iff completion token sum is even (mixed rewards).
        completions = seq[:, prompt_len:]
        rewards = (completions.sum(dim=-1) % 2 == 0).to(dtype=torch.float32)
        if rewards.std(unbiased=False) == 0.0:
            rewards[0] = 1.0 - rewards[0]

        mask = torch.zeros(group_size, seq.size(1) - 1, dtype=torch.float32)
        mask[:, prompt_len - 1 :] = 1.0

        log_pi = gather_token_logps(policy(seq), seq)
        with torch.no_grad():
            log_ref = gather_token_logps(ref_model(seq), seq)

        opt.zero_grad(set_to_none=True)
        if arm == "grpo":
            adv, _, zero_var = compute_group_advantages(rewards)
            loss, main_val, kl_val = compute_grpo_loss(log_pi, log_ref, mask, adv, kl_beta)
            did_step = True
        else:
            loss, main_val, kl_val, active = compute_filtered_sft_loss(log_pi, log_ref, mask, rewards, kl_beta)
            zero_var = 0.0
            did_step = active > 0

        if did_step:
            loss.backward()
            opt.step()

        history.append({
            "step": step,
            "reward_mean": float(rewards.mean().item()),
            "loss": float(loss.detach().item()),
            "main_loss": float(main_val.item()),
            "kl": float(kl_val.item()),
            "zero_var_frac": zero_var,
            "did_step": did_step,
        })

    return {"arm": arm, "steps": steps, "history": history}


def load_hf_lora_policy(model_id: str, revision: str | None, allow_download: bool, device: str):
    """Load Qwen3.5-0.8B-Base + PEFT LoRA (target_modules='all-linear'); refuse unapproved downloads."""
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer

    kwargs = {"local_files_only": not allow_download}
    if revision:
        kwargs["revision"] = revision
    tokenizer = AutoTokenizer.from_pretrained(model_id, **kwargs)
    dtype = torch.bfloat16 if device == "cuda" else torch.float32
    model = AutoModelForCausalLM.from_pretrained(model_id, torch_dtype=dtype, **kwargs).to(device)
    lora_cfg = LoraConfig(r=8, lora_alpha=16, lora_dropout=0.0, target_modules="all-linear", task_type="CAUSAL_LM")
    model = get_peft_model(model, lora_cfg)
    return tokenizer, model


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu-smoke", action="store_true", help="Run zero-download synthetic CPU verification loop")
    parser.add_argument("--arm", choices=["grpo", "filtered_sft"], default="grpo")
    parser.add_argument("--steps", type=int, default=3)
    parser.add_argument("--min-available-gib", type=float, default=DEFAULT_MIN_AVAILABLE_GIB)
    args = parser.parse_args()

    if args.cpu_smoke:
        res = run_synthetic_cpu_smoke(arm=args.arm, steps=args.steps)
        print(json.dumps(res, indent=2))
        return

    avail = check_memory_floor(args.min_available_gib)
    cotenants = detect_serving_cotenants()
    print(format_run_contract(
        run_name="preflight",
        arm=args.arm,
        model_id=DEFAULT_MODEL_ID,
        device="cuda" if torch.cuda.is_available() else "cpu",
        available_gib=avail,
        min_floor_gib=args.min_available_gib,
        cotenants=cotenants,
    ))
    raise SystemExit("Full HF/GPU run is gated on explicit Orin + download execution; pass --cpu-smoke for CPU check.")


if __name__ == "__main__":
    main()
