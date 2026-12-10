#!/usr/bin/env python3
"""
stage1_smoke_harness.py
Stage 1 Compatibility, Parity, State-Reset, Fresh-Process Reload, and
Prefix-Sliced 16k/32k 3x3 Transition Smoke Harness for Gamma + Doppler.

Stops closed on the first violated invariant and emits machine-readable receipts:
  - <out_dir>/stage1_receipt.json
  - <out_dir>/first_divergence.json
  - <out_dir>/patch_dt_bias_p05/{patch.safetensors, patch_manifest.json, rollback.sh}
"""

from __future__ import annotations

import argparse
import dataclasses
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from typing import Any, Literal

import numpy as np

Outcome = Literal["CORRECT", "COMPLETED_WRONG", "CAPPED"]
OUTCOME_ORDER: tuple[Outcome, Outcome, Outcome] = ("CORRECT", "COMPLETED_WRONG", "CAPPED")
CAPS_DEFAULT: tuple[int, ...] = (4096, 8192, 16384, 32768)

# Qwen/Qwen3.5-27B architectural constants (Feb 2026 BF16 + FP32-gate release)
EXPECTED_NUM_LAYERS = 64
EXPECTED_LINEAR_ATTN_LAYERS = 48  # l % 4 != 3
EXPECTED_FULL_ATTN_LAYERS = 16    # l % 4 == 3
EXPECTED_QWEN35_27B_SHARDS = 11
EXPECTED_QWEN35_27B_TENSORS = 1199
DT_BIAS_DELTA = 0.5


class GateFailure(RuntimeError):
    """Raised when a Stage 1 hard stop-gate fails."""


def sha256_file(path: Path, chunk_size: int = 8 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()


def read_safetensors_header(path: Path) -> tuple[int, dict[str, Any]]:
    with path.open("rb") as f:
        raw_len = f.read(8)
        if len(raw_len) != 8:
            raise GateFailure(f"Truncated safetensors file: {path}")
        (header_len,) = struct.unpack("<Q", raw_len)
        header_bytes = f.read(header_len)
        if len(header_bytes) != header_len:
            raise GateFailure(f"Truncated safetensors header in {path}")
    return header_len, json.loads(header_bytes.decode("utf-8"))


def write_minimal_f32_safetensors(path: Path, tensors: dict[str, np.ndarray], metadata: dict[str, str]) -> None:
    """Zero-dependency deterministic safetensors writer for F32 delta patches."""
    header: dict[str, Any] = {"__metadata__": metadata}
    blobs: list[bytes] = []
    offset = 0
    for name in sorted(tensors.keys()):
        arr = np.ascontiguousarray(tensors[name], dtype="<f4")
        raw = arr.tobytes()
        end = offset + len(raw)
        header[name] = {
            "dtype": "F32",
            "shape": list(arr.shape),
            "data_offsets": [offset, end],
        }
        blobs.append(raw)
        offset = end

    header_bytes = json.dumps(header, separators=(",", ":")).encode("utf-8")
    pad = (8 - (len(header_bytes) % 8)) % 8
    header_bytes += b" " * pad

    with path.open("wb") as f:
        f.write(struct.pack("<Q", len(header_bytes)))
        f.write(header_bytes)
        for b in blobs:
            f.write(b)


# ---------------------------------------------------------------------------
# Gate 1: Checkpoint & Tensor Identity Lock
# ---------------------------------------------------------------------------

@dataclass
class DtBiasLocation:
    layer_idx: int
    tensor_name: str
    shard_file: str
    dtype: str
    shape: list[int]
    data_start: int  # absolute file byte offset
    data_end: int


def verify_checkpoint_identity(
    model_dir: Path,
    expected_index_sha256: str | None = None,
    allow_nonstandard_shard_count: bool = False,
) -> tuple[dict[str, Any], list[DtBiasLocation]]:
    index_path = model_dir / "model.safetensors.index.json"
    config_path = model_dir / "config.json"
    if not index_path.is_file() or not config_path.is_file():
        raise GateFailure(f"Missing index or config.json in {model_dir}")

    index_sha = sha256_file(index_path)
    config_sha = sha256_file(config_path)
    if expected_index_sha256 and index_sha != expected_index_sha256:
        raise GateFailure(
            f"Index SHA-256 mismatch: expected {expected_index_sha256}, got {index_sha}"
        )

    index_data = json.loads(index_path.read_text(encoding="utf-8"))
    weight_map: dict[str, str] = index_data.get("weight_map", {})
    shard_files = sorted(set(weight_map.values()))

    if not allow_nonstandard_shard_count:
        if len(shard_files) != EXPECTED_QWEN35_27B_SHARDS:
            raise GateFailure(
                f"Shard count mismatch: got {len(shard_files)} shards, expected "
                f"{EXPECTED_QWEN35_27B_SHARDS} for Qwen/Qwen3.5-27B "
                "(15 shards = Qwen3.6-27B; 18 shards = Qwen3.8-27B)."
            )
        if len(weight_map) != EXPECTED_QWEN35_27B_TENSORS:
            raise GateFailure(
                f"Tensor count mismatch: got {len(weight_map)}, expected {EXPECTED_QWEN35_27B_TENSORS}"
            )

    shard_hashes: dict[str, str] = {}
    shard_headers: dict[str, tuple[int, dict[str, Any]]] = {}
    for shard_name in shard_files:
        sp = model_dir / shard_name
        if not sp.is_file():
            raise GateFailure(f"Missing weight shard: {sp}")
        shard_hashes[shard_name] = sha256_file(sp)
        shard_headers[shard_name] = read_safetensors_header(sp)

    # Locate all 48 Gated DeltaNet dt_bias tensors across both VLM and text-only HF prefixes.
    dt_pat = re.compile(r"^model\.(?:language_model\.)?layers\.(\d+)\.linear_attn\.dt_bias$")
    locations: list[DtBiasLocation] = []
    f32_tensor_count = 0

    for shard_name, (header_len, header) in shard_headers.items():
        base_offset = 8 + header_len
        for t_name, meta in header.items():
            if t_name == "__metadata__":
                continue
            if meta.get("dtype") == "F32":
                f32_tensor_count += 1
            m = dt_pat.match(t_name)
            if m:
                layer_idx = int(m.group(1))
                dtype = meta["dtype"]
                shape = list(meta["shape"])
                rel_start, rel_end = meta["data_offsets"]
                if dtype != "F32":
                    raise GateFailure(
                        f"{t_name} has dtype={dtype}, expected F32. "
                        "Downcasting Qwen3.5-27B SSM gates to BF16 corrupts baseline decay."
                    )
                expected_nbytes = 4 * math.prod(shape)
                if (rel_end - rel_start) != expected_nbytes:
                    raise GateFailure(f"Byte-size mismatch on {t_name}")
                locations.append(
                    DtBiasLocation(
                        layer_idx=layer_idx,
                        tensor_name=t_name,
                        shard_file=shard_name,
                        dtype=dtype,
                        shape=shape,
                        data_start=base_offset + rel_start,
                        data_end=base_offset + rel_end,
                    )
                )

    locations.sort(key=lambda x: x.layer_idx)
    found_layers = [loc.layer_idx for loc in locations]
    expected_layers = [l for l in range(EXPECTED_NUM_LAYERS) if (l % 4) != 3]

    if not allow_nonstandard_shard_count:
        if len(locations) != EXPECTED_LINEAR_ATTN_LAYERS or found_layers != expected_layers:
            raise GateFailure(
                f"Expected 48 Gated DeltaNet dt_bias layers at l%4!=3, found {len(locations)}: {found_layers}"
            )
    elif not locations:
        raise GateFailure("Zero linear_attn.dt_bias tensors found in checkpoint.")

    receipt = {
        "index_sha256": index_sha,
        "config_sha256": config_sha,
        "num_shards": len(shard_files),
        "num_tensors": len(weight_map),
        "f32_tensor_count": f32_tensor_count,
        "dt_bias_count": len(locations),
        "dt_bias_shape": locations[0].shape,
        "shard_sha256": shard_hashes,
    }
    return receipt, locations


# ---------------------------------------------------------------------------
# Binary-Exact Delta Patcher & Overlay Builder (Zero Base Mutation)
# ---------------------------------------------------------------------------

def build_dt_bias_patch_and_overlay(
    base_model_dir: Path,
    patch_out_dir: Path,
    overlay_model_dir: Path,
    locations: list[DtBiasLocation],
    base_shard_hashes: dict[str, str],
    delta: float = DT_BIAS_DELTA,
) -> dict[str, Any]:
    patch_out_dir.mkdir(parents=True, exist_ok=True)
    if overlay_model_dir.exists():
        shutil.rmtree(overlay_model_dir)
    overlay_model_dir.mkdir(parents=True)

    touched_by_shard: dict[str, list[DtBiasLocation]] = {}
    for loc in locations:
        touched_by_shard.setdefault(loc.shard_file, []).append(loc)

    # Hardlink (or read-only symlink fallback) every untouched file; copy only touched shards.
    for item in base_model_dir.iterdir():
        if not item.is_file():
            continue
        dst = overlay_model_dir / item.name
        if item.name in touched_by_shard:
            shutil.copyfile(item, dst)
        else:
            try:
                os.link(item, dst)
            except OSError:
                os.symlink(item.resolve(), dst)

    delta_tensors: dict[str, np.ndarray] = {}
    patched_shard_hashes: dict[str, str] = {}
    delta_f32 = np.float32(delta)
    l2_sq_sum = 0.0
    max_abs_delta = 0.0

    for shard_name, shard_locs in touched_by_shard.items():
        dst_shard = overlay_model_dir / shard_name
        with dst_shard.open("r+b") as f:
            for loc in shard_locs:
                f.seek(loc.data_start)
                raw = f.read(loc.data_end - loc.data_start)
                before = np.frombuffer(raw, dtype="<f4").copy().reshape(loc.shape)
                after = (before + delta_f32).astype("<f4")
                diff = after - before
                l2_sq_sum += float(np.sum(diff.astype(np.float64) ** 2))
                max_abs_delta = max(max_abs_delta, float(np.max(np.abs(diff))))
                delta_tensors[loc.tensor_name] = diff
                f.seek(loc.data_start)
                f.write(after.tobytes())

        # Verify every byte outside dt_bias offsets in dst_shard matches base_shard exactly.
        src_bytes = (base_model_dir / shard_name).read_bytes()
        dst_bytes = dst_shard.read_bytes()
        if len(src_bytes) != len(dst_bytes):
            raise GateFailure(f"Shard length changed after binary slice patch: {shard_name}")
        mask = np.ones(len(src_bytes), dtype=bool)
        for loc in shard_locs:
            mask[loc.data_start : loc.data_end] = False
        src_arr = np.frombuffer(src_bytes, dtype=np.uint8)
        dst_arr = np.frombuffer(dst_bytes, dtype=np.uint8)
        if not np.array_equal(src_arr[mask], dst_arr[mask]):
            raise GateFailure(f"Corrupted non-target bytes in touched shard {shard_name}")
        patched_shard_hashes[shard_name] = sha256_file(dst_shard)

    # Re-verify touched base shards to prove zero mutation of base checkpoint.
    for shard_name in touched_by_shard:
        now_sha = sha256_file(base_model_dir / shard_name)
        if now_sha != base_shard_hashes[shard_name]:
            raise GateFailure(f"CRITICAL: Base shard {shard_name} mutated during patching!")

    patch_st_path = patch_out_dir / "patch.safetensors"
    write_minimal_f32_safetensors(
        patch_st_path,
        delta_tensors,
        metadata={"edit_kind": "additive_delta", "dt_bias_delta": str(delta)},
    )
    patch_sha = sha256_file(patch_st_path)

    rollback_sh = patch_out_dir / "rollback.sh"
    rollback_sh.write_text(
        f"#!/usr/bin/env bash\nset -euo pipefail\nrm -rf {json.dumps(str(overlay_model_dir.resolve()))}\n"
        f"echo 'Removed patched overlay; immutable base remains at {base_model_dir.resolve()}'\n",
        encoding="utf-8",
    )
    rollback_sh.chmod(0o755)

    manifest = {
        "delta_scalar": delta,
        "touched_tensor_count": len(locations),
        "touched_tensors": [loc.tensor_name for loc in locations],
        "touched_shards": sorted(touched_by_shard.keys()),
        "patch_safetensors_sha256": patch_sha,
        "l2_norm": math.sqrt(l2_sq_sum),
        "max_abs_delta": max_abs_delta,
        "base_shard_sha256": {k: base_shard_hashes[k] for k in sorted(touched_by_shard)},
        "patched_shard_sha256": patched_shard_hashes,
        "overlay_model_dir": str(overlay_model_dir.resolve()),
    }
    (patch_out_dir / "patch_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


# ---------------------------------------------------------------------------
# Doppler Subprocess Client & Reference Logit Math
# ---------------------------------------------------------------------------

class DopplerBridgeProcess:
    def __init__(self, bridge_mjs: Path, model_dir: Path, cache_dir: Path, doppler_entry: str | None = None):
        cmd = ["node", str(bridge_mjs), "--model-dir", str(model_dir), "--cache-dir", str(cache_dir)]
        if doppler_entry:
            cmd.extend(["--doppler-entry", doppler_entry])
        self.proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        assert self.proc.stdout is not None
        banner_line = self.proc.stdout.readline()
        if not banner_line:
            err = self.proc.stderr.read() if self.proc.stderr else ""
            raise GateFailure(f"Doppler bridge failed to start: {err}")
        self.banner = json.loads(banner_line)
        if not self.banner.get("ready"):
            raise GateFailure(f"Doppler bridge returned non-ready banner: {self.banner}")
        self._req_id = 0

    def request(self, cmd: str, params: dict[str, Any] | None = None) -> Any:
        self._req_id += 1
        payload = {"id": self._req_id, "cmd": cmd, "params": params or {}}
        assert self.proc.stdin is not None and self.proc.stdout is not None
        self.proc.stdin.write(json.dumps(payload) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            err = self.proc.stderr.read() if self.proc.stderr else ""
            raise GateFailure(f"Doppler bridge EOF on {cmd}: {err}")
        resp = json.loads(line)
        if not resp.get("ok"):
            raise GateFailure(f"Doppler bridge error on {cmd}: {resp.get('error')}")
        return resp.get("data")

    def close(self) -> None:
        if self.proc.poll() is None:
            try:
                self.request("shutdown")
            except Exception:
                self.proc.kill()
            self.proc.wait(timeout=10)


def compute_exact_logit_parity(
    ref_logits_f32: np.ndarray,
    dop_logits_f32: np.ndarray,
    prompt_id: str,
) -> tuple[dict[str, float], dict[str, Any] | None]:
    """
    Computes exact full-vocab forward KL(P_ref || P_doppler), top-1 agreement,
    and captures the first token index where top-1 disagrees or token KL >= 1e-4.
    """
    if ref_logits_f32.shape != dop_logits_f32.shape:
        raise GateFailure(f"Logit shape mismatch: ref={ref_logits_f32.shape} vs dop={dop_logits_f32.shape}")
    if not np.all(np.isfinite(ref_logits_f32)) or not np.all(np.isfinite(dop_logits_f32)):
        raise GateFailure(f"Non-finite logits detected on {prompt_id}")

    # Stable log-softmax in float64 to avoid catastrophic cancellation across 248,320 vocab entries.
    ref64 = ref_logits_f32.astype(np.float64)
    dop64 = dop_logits_f32.astype(np.float64)

    ref_lse = np.log(np.sum(np.exp(ref64 - np.max(ref64, axis=-1, keepdims=True)), axis=-1, keepdims=True)) + np.max(ref64, axis=-1, keepdims=True)
    dop_lse = np.log(np.sum(np.exp(dop64 - np.max(dop64, axis=-1, keepdims=True)), axis=-1, keepdims=True)) + np.max(dop64, axis=-1, keepdims=True)

    log_p = ref64 - ref_lse
    log_q = dop64 - dop_lse
    p = np.exp(log_p)

    per_token_kl = np.sum(p * (log_p - log_q), axis=-1)
    ref_top1 = np.argmax(ref64, axis=-1)
    dop_top1 = np.argmax(dop64, axis=-1)
    matches = (ref_top1 == dop_top1)

    first_div: dict[str, Any] | None = None
    bad_indices = np.where((~matches) | (per_token_kl >= 1e-4))[0]
    if len(bad_indices) > 0:
        idx = int(bad_indices[0])
        r_top5 = np.argsort(ref64[idx])[-5:][::-1]
        d_top5 = np.argsort(dop64[idx])[-5:][::-1]
        first_div = {
            "prompt_id": prompt_id,
            "token_offset": idx,
            "token_kl": float(per_token_kl[idx]),
            "ref_top1": int(ref_top1[idx]),
            "doppler_top1": int(dop_top1[idx]),
            "ref_top5": [{"token_id": int(t), "logit": float(ref64[idx, t])} for t in r_top5],
            "doppler_top5": [{"token_id": int(t), "logit": float(dop64[idx, t])} for t in d_top5],
        }

    metrics = {
        "num_tokens": int(ref64.shape[0]),
        "mean_kl": float(np.mean(per_token_kl)),
        "max_kl": float(np.max(per_token_kl)),
        "top1_agreement": float(np.mean(matches)),
    }
    return metrics, first_div


# ---------------------------------------------------------------------------
# Gate 3: Resident Linear-Attention State-Reset & seqLen Torture Check
# ---------------------------------------------------------------------------

def evaluate_state_reset_drifts(
    cold_logprobs: list[float],
    after_long_logprobs: list[float],
    after_short_gen_logprobs: list[float],
    after_overlay_reset_logprobs: list[float] | None = None,
    tol: float = 1e-6,
) -> dict[str, Any]:
    cold = np.asarray(cold_logprobs, dtype=np.float64)
    drifts = {
        "after_long_prefill_1536_to_97": float(np.max(np.abs(np.asarray(after_long_logprobs) - cold))),
        "after_short_generate_13_to_97": float(np.max(np.abs(np.asarray(after_short_gen_logprobs) - cold))),
    }
    if after_overlay_reset_logprobs is not None:
        drifts["after_in_session_overlay_reset"] = float(
            np.max(np.abs(np.asarray(after_overlay_reset_logprobs) - cold))
        )

    worst_case, worst_val = max(drifts.items(), key=lambda kv: kv[1])
    if not np.isfinite(worst_val) or worst_val > tol:
        raise GateFailure(
            f"Linear-attention state-reset leak in '{worst_case}': "
            f"max_abs_logprob_drift={worst_val:.3e} exceeds {tol:.1e}"
        )
    return {"max_abs_drifts": drifts, "tolerance": tol, "passed": True}


# ---------------------------------------------------------------------------
# Gate 5: Balanced \boxed{} Grading & Prefix-Sliced 16k / 32k 3x3 Transitions
# ---------------------------------------------------------------------------

def extract_last_boxed(text: str) -> str | None:
    """Extracts the last balanced \\boxed{...} expression, handling arbitrarily nested braces."""
    needle = "\\boxed{"
    start_idx = text.rfind(needle)
    if start_idx == -1:
        return None
    i = start_idx + len(needle)
    depth = 1
    chars: list[str] = []
    while i < len(text) and depth > 0:
        ch = text[i]
        if ch == "{":
            depth += 1
            chars.append(ch)
        elif ch == "}":
            depth -= 1
            if depth > 0:
                chars.append(ch)
        else:
            chars.append(ch)
        i += 1
    return "".join(chars).strip() if depth == 0 else None


def normalize_math_answer(ans: str) -> str:
    s = ans.strip()
    for cmd in ("\\left", "\\right", "\\$", "$", "\\,", "\\!", " "):
        s = s.replace(cmd, "")
    s = s.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac")
    if s.endswith("."):
        s = s[:-1]
    return s


def answers_equivalent(pred: str | None, gold: str) -> bool:
    if pred is None:
        return False
    np_pred = normalize_math_answer(pred)
    np_gold = normalize_math_answer(gold)
    if np_pred == np_gold:
        return True
    try:
        import sympy as sp
        from sympy.parsing.latex import parse_latex
        diff = sp.simplify(parse_latex(np_pred) - parse_latex(np_gold))
        return diff == 0
    except Exception:
        return False


@dataclass
class Trajectory32k:
    problem_id: str
    draw_id: int
    gold_answer: str
    token_ids: list[int]
    hit_eos_at_32k: bool


def classify_prefix_at_cap(
    traj: Trajectory32k,
    cap: int,
    decode_fn: Any,
) -> Outcome:
    """
    Exact causal prefix-slicing rule:
    - If len(token_ids) > cap, decoding under max_new_tokens=cap would hit the cap without EOS -> CAPPED.
    - If len(token_ids) == cap and not hit_eos_at_32k -> CAPPED.
    - Otherwise, the model terminated with EOS at len(token_ids) <= cap -> grade final \\boxed{}.
    """
    n = len(traj.token_ids)
    if n > cap or (n == cap and not traj.hit_eos_at_32k):
        return "CAPPED"
    text = decode_fn(traj.token_ids)
    pred = extract_last_boxed(text)
    return "CORRECT" if answers_equivalent(pred, traj.gold_answer) else "COMPLETED_WRONG"


def build_3x3_transition_report(
    base_trajs: list[Trajectory32k],
    patched_trajs: list[Trajectory32k],
    decode_fn: Any,
    caps: tuple[int, ...] = CAPS_DEFAULT,
) -> dict[str, Any]:
    if len(base_trajs) != len(patched_trajs):
        raise GateFailure("Mismatched trajectory counts between Base and Patched")

    by_key_patched = {(t.problem_id, t.draw_id): t for t in patched_trajs}
    total = len(base_trajs)
    reports: dict[str, Any] = {}

    for cap in caps:
        matrix: dict[str, dict[str, int]] = {
            r: {c: 0 for c in OUTCOME_ORDER} for r in OUTCOME_ORDER
        }
        for b_traj in base_trajs:
            key = (b_traj.problem_id, b_traj.draw_id)
            if key not in by_key_patched:
                raise GateFailure(f"Missing paired patched trajectory for {key}")
            p_traj = by_key_patched[key]
            b_out = classify_prefix_at_cap(b_traj, cap, decode_fn)
            p_out = classify_prefix_at_cap(p_traj, cap, decode_fn)
            matrix[b_out][p_out] += 1

        b_corr = sum(matrix["CORRECT"].values())
        b_cap = sum(matrix["CAPPED"].values())
        b_comp = total - b_cap

        p_corr = sum(matrix[r]["CORRECT"] for r in OUTCOME_ORDER)
        p_cap = sum(matrix[r]["CAPPED"] for r in OUTCOME_ORDER)
        p_comp = total - p_cap

        b_only_right = matrix["CORRECT"]["COMPLETED_WRONG"] + matrix["CORRECT"]["CAPPED"]
        p_only_right = matrix["COMPLETED_WRONG"]["CORRECT"] + matrix["CAPPED"]["CORRECT"]

        uncap_net = matrix["CAPPED"]["CORRECT"] - matrix["CORRECT"]["CAPPED"]
        reasoning_net = matrix["COMPLETED_WRONG"]["CORRECT"] - matrix["CORRECT"]["COMPLETED_WRONG"]

        reports[str(cap)] = {
            "n_draws": total,
            "base_accuracy": b_corr / total,
            "patched_accuracy": p_corr / total,
            "accuracy_delta": (p_corr - b_corr) / total,
            "base_capped_rate": b_cap / total,
            "patched_capped_rate": p_cap / total,
            "capped_rate_delta": (p_cap - b_cap) / total,
            "base_cond_acc_given_completed": (b_corr / b_comp) if b_comp else None,
            "patched_cond_acc_given_completed": (p_corr / p_comp) if p_comp else None,
            "discordant_patched_only_correct": p_only_right,
            "discordant_base_only_correct": b_only_right,
            "net_gain_from_uncapping_draws": uncap_net,
            "net_gain_on_completed_draws": reasoning_net,
            "matrix_3x3_base_rows_patched_cols": matrix,
        }
    return reports


# ---------------------------------------------------------------------------
# End-to-End Stage 1 Execution & Zero-GPU Self-Test
# ---------------------------------------------------------------------------

def run_reference_pytorch_canaries(model_dir: Path, canary_token_lists: list[list[int]], out_dir: Path) -> list[Path]:
    """Runs isolated BF16 + FP32-gate reference prefill in PyTorch and dumps binary [T-1, V] float32 logits."""
    import torch
    from transformers import AutoConfig, AutoModelForCausalLM, AutoModelForImageTextToText

    cfg = AutoConfig.from_pretrained(model_dir, trust_remote_code=True)
    loader = AutoModelForImageTextToText if hasattr(cfg, "vision_config") else AutoModelForCausalLM
    model = loader.from_pretrained(
        model_dir,
        torch_dtype="auto",  # Honors checkpoint BF16 weights + F32 A_log / dt_bias
        device_map="auto",
        trust_remote_code=True,
    )
    model.eval()
    paths: list[Path] = []
    with torch.no_grad():
        for idx, toks in enumerate(canary_token_lists):
            inp = torch.tensor([toks], dtype=torch.long, device=model.device)
            logits = model(input_ids=inp).logits[0, :-1, :].to(torch.float32).cpu().numpy()
            p = out_dir / f"ref_canary_{idx}.f32"
            np.ascontiguousarray(logits, dtype="<f4").tofile(p)
            paths.append(p)
    del model
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return paths


def run_live_stage1(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    base_dir = Path(args.model_dir).resolve()
    bridge_mjs = Path(args.bridge_mjs).resolve()

    receipt: dict[str, Any] = {"stage": "stage1_smoke", "started_at_unix": time.time(), "gates": {}}
    first_divergences: list[dict[str, Any]] = []

    try:
        from transformers import AutoTokenizer
        tokenizer = AutoTokenizer.from_pretrained(base_dir, trust_remote_code=True)
        eos_ids = [tokenizer.eos_token_id] if isinstance(tokenizer.eos_token_id, int) else list(tokenizer.eos_token_id)

        # GATE 1: Checkpoint identity & F32 dt_bias verification
        g1, locations = verify_checkpoint_identity(base_dir, args.expected_index_sha256)
        receipt["gates"]["gate1_identity"] = {"passed": True, **g1}

        # Deterministic canary sequences spanning short, math LaTeX, and 1536-token DeltaNet saturation
        canary_texts = [
            "Compute the exact value of \\int_0^1 \\frac{\\ln(1+x)}{1+x^2} dx. Let us think step by step.\n",
            "Let A be a 3x3 matrix with eigenvalues 1, 2, 3. Find \\operatorname{tr}(A^4 - 2A^2 + I).\n",
        ]
        canary_tokens = [tokenizer.encode(t, add_special_tokens=True) for t in canary_texts]
        state_probe_c = tokenizer.encode(
            "Prove that if p is prime and p > 3, then p^2 \\equiv 1 \\pmod{24}.", add_special_tokens=True
        )
        poison_long = (tokenizer.encode("Consider the sequence x_{n+1} = (x_n + 2/x_n)/2. ", add_special_tokens=False) * 140)[:1536]
        poison_short = tokenizer.encode("2 + 2 =", add_special_tokens=True)

        with tempfile.TemporaryDirectory(prefix="stage1_logits_") as tmp_str:
            tmp_dir = Path(tmp_str)

            # GATE 2: Reference BF16 vs Doppler logit parity
            ref_paths = run_reference_pytorch_canaries(base_dir, canary_tokens, tmp_dir)
            base_cache = out_dir / "cache_base"
            dop_base = DopplerBridgeProcess(bridge_mjs, base_dir, base_cache, args.doppler_entry)
            try:
                parity_summaries = []
                for idx, toks in enumerate(canary_tokens):
                    dop_path = tmp_dir / f"dop_canary_{idx}.f32"
                    meta = dop_base.request("score_tokens", {"tokenIds": toks, "outLogitsPath": str(dop_path)})
                    vocab_size = int(meta["vocabSize"])
                    t_len = len(toks) - 1
                    ref_arr = np.fromfile(ref_paths[idx], dtype="<f4").reshape(t_len, vocab_size)
                    dop_arr = np.fromfile(dop_path, dtype="<f4").reshape(t_len, vocab_size)
                    m, div = compute_exact_logit_parity(ref_arr, dop_arr, f"canary_{idx}")
                    parity_summaries.append(m)
                    if div:
                        first_divergences.append(div)

                mean_kl = float(np.mean([x["mean_kl"] for x in parity_summaries]))
                min_top1 = float(np.min([x["top1_agreement"] for x in parity_summaries]))
                if mean_kl >= 1e-4 or min_top1 < 0.995:
                    raise GateFailure(
                        f"Gate 2 Reference Parity Failed: mean_kl={mean_kl:.3e} (limit <1e-4), "
                        f"min_top1={min_top1:.4f} (limit >=0.995)"
                    )
                receipt["gates"]["gate2_reference_parity"] = {
                    "passed": True,
                    "mean_kl": mean_kl,
                    "min_top1_agreement": min_top1,
                    "canaries": parity_summaries,
                }

                # GATE 3: Resident linear-attention state-reset torture check
                cold_lp = dop_base.request("score_tokens", {"tokenIds": state_probe_c})["targetLogprobs"]
                dop_base.request("score_tokens", {"tokenIds": poison_long})
                after_long_lp = dop_base.request("score_tokens", {"tokenIds": state_probe_c})["targetLogprobs"]
                dop_base.request("generate", {
                    "promptTokenIds": poison_short, "maxNewTokens": 48,
                    "temperature": 0.0, "topP": 1.0, "seed": 11, "eosTokenIds": eos_ids,
                })
                after_short_lp = dop_base.request("score_tokens", {"tokenIds": state_probe_c})["targetLogprobs"]

                # Save base logits on canary_0 before closing for Gate 4 intervention proof
                base_c0_path = tmp_dir / "base_c0.f32"
                c0_meta = dop_base.request("score_tokens", {"tokenIds": canary_tokens[0], "outLogitsPath": str(base_c0_path)})
                c0_shape = (len(canary_tokens[0]) - 1, int(c0_meta["vocabSize"]))
                base_c0_logits = np.fromfile(base_c0_path, dtype="<f4").reshape(c0_shape)
            finally:
                dop_base.close()

            # Build binary-slice delta patch & overlay (leaves base_dir untouched)
            patch_dir = out_dir / "patch_dt_bias_p05"
            overlay_dir = out_dir / "overlay_qwen35_27b_dt_p05"
            patch_manifest = build_dt_bias_patch_and_overlay(
                base_dir, patch_dir, overlay_dir, locations, g1["shard_sha256"], DT_BIAS_DELTA
            )

            # Optional in-session overlay reset check if Doppler session exposes applyOverlay/clearOverlay
            receipt["gates"]["gate3_linear_attn_state_reset"] = evaluate_state_reset_drifts(
                cold_lp, after_long_lp, after_short_lp
            )

            # GATE 4: Fresh-process patch reload parity (two distinct fresh processes + isolated caches)
            p_proc1 = DopplerBridgeProcess(bridge_mjs, overlay_dir, out_dir / "cache_patch_p1", args.doppler_entry)
            p_proc2 = DopplerBridgeProcess(bridge_mjs, overlay_dir, out_dir / "cache_patch_p2", args.doppler_entry)
            try:
                p1_path = tmp_dir / "patch_p1.f32"
                p2_path = tmp_dir / "patch_p2.f32"
                p_proc1.request("score_tokens", {"tokenIds": canary_tokens[0], "outLogitsPath": str(p1_path)})
                p_proc2.request("score_tokens", {"tokenIds": canary_tokens[0], "outLogitsPath": str(p2_path)})
                p1_logits = np.fromfile(p1_path, dtype="<f4").reshape(c0_shape)
                p2_logits = np.fromfile(p2_path, dtype="<f4").reshape(c0_shape)

                reload_max_diff = float(np.max(np.abs(p1_logits - p2_logits)))
                shift_vs_base = float(np.max(np.abs(p1_logits - base_c0_logits)))
                if reload_max_diff > 1e-6:
                    raise GateFailure(f"Fresh-process patch reload diverged: max_abs_diff={reload_max_diff:.3e}")
                if shift_vs_base <= 1e-3:
                    raise GateFailure(
                        f"Patched dt_bias+=0.5 produced near-zero logit change ({shift_vs_base:.3e}); "
                        "Doppler likely served a cached unpatched Capsule or ignored F32 dt_bias."
                    )
                receipt["gates"]["gate4_patch_reload_parity"] = {
                    "passed": True,
                    "fresh_process_reload_max_abs_diff": reload_max_diff,
                    "max_abs_logit_shift_vs_base": shift_vs_base,
                    "patch_manifest": patch_manifest,
                }
            finally:
                p_proc1.close()
                p_proc2.close()

        # GATE 5: Minimal prefix-sliced 16k & 32k 3x3 transition check + causal invariance verification
        problems = [json.loads(line) for line in Path(args.smoke_problems_jsonl).read_text(encoding="utf-8").splitlines() if line.strip()]
        problems = problems[: args.max_problems]

        def collect_32k_arm(target_model_dir: Path, cache_tag: str, check_16k_invariance: bool) -> list[Trajectory32k]:
            proc = DopplerBridgeProcess(bridge_mjs, target_model_dir, out_dir / cache_tag, args.doppler_entry)
            trajs: list[Trajectory32k] = []
            try:
                for p_idx, item in enumerate(problems):
                    messages = [{"role": "user", "content": item["problem"]}]
                    prompt_ids = tokenizer.apply_chat_template(messages, add_generation_prompt=True)
                    for draw_id in range(args.draws_per_problem):
                        seed = 10_000 + p_idx * 100 + draw_id
                        res32 = proc.request("generate", {
                            "promptTokenIds": prompt_ids,
                            "maxNewTokens": 32768,
                            "temperature": args.temperature,
                            "topP": 0.95,
                            "seed": seed,
                            "eosTokenIds": eos_ids,
                        })
                        if check_16k_invariance and p_idx < 2 and draw_id == 0:
                            res16 = proc.request("generate", {
                                "promptTokenIds": prompt_ids,
                                "maxNewTokens": 16384,
                                "temperature": args.temperature,
                                "topP": 0.95,
                                "seed": seed,
                                "eosTokenIds": eos_ids,
                            })
                            expected_prefix = res32["outputTokenIds"][:16384]
                            if res16["outputTokenIds"] != expected_prefix:
                                raise GateFailure(
                                    f"Causal prefix invariance failed on problem {item['id']}: "
                                    "maxNewTokens=16384 diverged from tokens[:16384] of 32768 run!"
                                )
                        trajs.append(
                            Trajectory32k(
                                problem_id=str(item["id"]),
                                draw_id=draw_id,
                                gold_answer=str(item["answer"]),
                                token_ids=res32["outputTokenIds"],
                                hit_eos_at_32k=bool(res32["hitEos"]),
                            )
                        )
            finally:
                proc.close()
            return trajs

        base_trajs = collect_32k_arm(base_dir, "cache_eval_base", check_16k_invariance=True)
        patched_trajs = collect_32k_arm(overlay_dir, "cache_eval_patched", check_16k_invariance=False)

        transitions = build_3x3_transition_report(
            base_trajs,
            patched_trajs,
            decode_fn=lambda ids: tokenizer.decode(ids, skip_special_tokens=True),
        )
        base_16k_acc = transitions["16384"]["base_accuracy"]
        if abs(base_16k_acc - 0.572) > args.baseline_acc_tolerance:
            raise GateFailure(
                f"Gate 5 Baseline Mismatch: 16k base accuracy={base_16k_acc:.3f} outside 0.572 +/- {args.baseline_acc_tolerance:.3f}"
            )
        receipt["gates"]["gate5_prefix_sliced_3x3"] = {"passed": True, "by_cap": transitions}
        receipt["passed_all_gates"] = True
        return 0

    except GateFailure as exc:
        receipt["passed_all_gates"] = False
        receipt["failure_reason"] = str(exc)
        sys.stderr.write(f"[STAGE 1 STOP-GATE TRIGGERED] {exc}\n")
        return 2
    finally:
        receipt["finished_at_unix"] = time.time()
        (out_dir / "stage1_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        (out_dir / "first_divergence.json").write_text(json.dumps(first_divergences, indent=2), encoding="utf-8")


def run_zero_gpu_selftest() -> int:
    """Deterministic local verification of binary patching, stop-gates, and 3x3 prefix slicing (0 GPU)."""
    with tempfile.TemporaryDirectory(prefix="stage1_selftest_") as tmp:
        root = Path(tmp)
        base_dir = root / "mock_qwen35"
        base_dir.mkdir()
        (base_dir / "config.json").write_text('{"model_type":"qwen3_5"}', encoding="utf-8")

        # Build a synthetic shard with both BF16-sized raw bytes and F32 dt_bias tensors
        t0 = np.ones((48,), dtype="<f4") * 0.25
        t1 = np.arange(64, dtype="<u2")  # simulated BF16 untouched tensor
        header = {
            "__metadata__": {"format": "pt"},
            "model.language_model.layers.0.linear_attn.dt_bias": {"dtype": "F32", "shape": [48], "data_offsets": [0, 192]},
            "model.language_model.layers.0.linear_attn.out_proj.weight": {"dtype": "BF16", "shape": [8, 8], "data_offsets": [192, 320]},
        }
        hb = json.dumps(header, separators=(",", ":")).encode("utf-8")
        hb += b" " * ((8 - len(hb) % 8) % 8)
        shard_name = "model.safetensors-00001-of-00011.safetensors"
        with (base_dir / shard_name).open("wb") as f:
            f.write(struct.pack("<Q", len(hb)))
            f.write(hb)
            f.write(t0.tobytes())
            f.write(t1.tobytes())

        (base_dir / "model.safetensors.index.json").write_text(
            json.dumps({"weight_map": {k: shard_name for k in header if k != "__metadata__"}}),
            encoding="utf-8",
        )

        g1, locs = verify_checkpoint_identity(base_dir, allow_nonstandard_shard_count=True)
        manifest = build_dt_bias_patch_and_overlay(
            base_dir, root / "patch", root / "overlay", locs, g1["shard_sha256"], delta=0.5
        )
        assert math.isclose(manifest["max_abs_delta"], 0.5, rel_tol=1e-6)
        _, ov_header = read_safetensors_header(root / "overlay" / shard_name)
        assert ov_header == header

        # Verify state-reset gate catches a 2e-5 recurrent leak
        caught = False
        try:
            evaluate_state_reset_drifts([0.1, -0.4], [0.1, -0.4 + 2e-5], [0.1, -0.4], tol=1e-6)
        except GateFailure:
            caught = True
        assert caught, "State-reset gate failed to reject 2e-5 drift"

        # Verify balanced \boxed{} + 16k vs 32k prefix-sliced 3x3 transition accounting
        vocab = {1: "work ", 2: "\\boxed{\\frac{1}{2}}", 3: "\\boxed{99}", 99: ""}
        decode = lambda ids: "".join(vocab.get(i, "x") for i in ids)

        # Draw 0: Base finishes at token 20,000 (CAPPED at 16k, CORRECT at 32k); Patched finishes at 12,000 (CORRECT at both)
        b0 = Trajectory32k("p1", 0, "\\frac{1}{2}", [1] * 19998 + [2, 99], hit_eos_at_32k=True)
        p0 = Trajectory32k("p1", 0, "\\frac{1}{2}", [1] * 11998 + [2, 99], hit_eos_at_32k=True)
        # Draw 1: Base COMPLETED_WRONG at 5,000; Patched CORRECT at 4,500
        b1 = Trajectory32k("p2", 0, "\\frac{1}{2}", [1] * 4998 + [3, 99], hit_eos_at_32k=True)
        p1 = Trajectory32k("p2", 0, "\\frac{1}{2}", [1] * 4498 + [2, 99], hit_eos_at_32k=True)

        rep = build_3x3_transition_report([b0, b1], [p0, p1], decode, caps=(16384, 32768))
        assert rep["16384"]["matrix_3x3_base_rows_patched_cols"]["CAPPED"]["CORRECT"] == 1
        assert rep["16384"]["matrix_3x3_base_rows_patched_cols"]["COMPLETED_WRONG"]["CORRECT"] == 1
        assert rep["32768"]["matrix_3x3_base_rows_patched_cols"]["CAPPED"]["CORRECT"] == 0
        assert rep["32768"]["matrix_3x3_base_rows_patched_cols"]["CORRECT"]["CORRECT"] == 1
        assert rep["32768"]["net_gain_from_uncapping_draws"] == 0
        assert rep["32768"]["net_gain_on_completed_draws"] == 1

    print("Stage 1 zero-GPU self-test PASSED (binary F32 patcher, leak detector, nested boxed parser, 16k/32k 3x3 slicer).")
    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Stage 1 Gamma + Doppler Parity & 3x3 Transition Smoke Harness")
    p.add_argument("--selftest", action="store_true", help="Run zero-GPU unit self-tests and exit")
    p.add_argument("--model-dir", type=str, help="Immutable base Qwen/Qwen3.5-27B checkpoint directory")
    p.add_argument("--bridge-mjs", type=str, default="./stage1_doppler_bridge.mjs")
    p.add_argument("--doppler-entry", type=str, default=None, help="Path to local doppler/src/index.js or doppler-gpu")
    p.add_argument("--smoke-problems-jsonl", type=str, help="JSONL with {'id', 'problem', 'answer'} fields")
    p.add_argument("--out-dir", type=str, default="./stage1_out")
    p.add_argument("--expected-index-sha256", type=str, default=None)
    p.add_argument("--max-problems", type=int, default=25)
    p.add_argument("--draws-per-problem", type=int, default=2)
    p.add_argument("--temperature", type=float, default=0.6)
    p.add_argument("--baseline-acc-tolerance", type=float, default=0.14)
    return p


if __name__ == "__main__":
    parser = build_arg_parser()
    cli_args = parser.parse_args()
    if cli_args.selftest:
        sys.exit(run_zero_gpu_selftest())
    if not cli_args.model_dir or not cli_args.smoke_problems_jsonl:
        parser.error("--model-dir and --smoke-problems-jsonl are required unless --selftest is set")
    sys.exit(run_live_stage1(cli_args))

