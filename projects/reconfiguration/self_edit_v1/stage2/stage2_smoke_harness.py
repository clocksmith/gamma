#!/usr/bin/env python3
"""
stage2_smoke_harness.py
Stage 2 Compatibility, Parity, State-Reset, Fresh-Process Reload, and
Prefix-Sliced 16k/32k 4x4 Transition Smoke Harness for Self-Edit v1.

Derived from smoke_draft/stage1_smoke_harness.py with all 10 audited defects fixed:
  1. Check 4 closes the first patched process before starting the second (no dual 27B load).
  2. Check 3 runs and is evaluated before building the patched checkpoint copy.
  3. Check 3 supports 4 orders including an explicit in-session overlay-reset hook.
  4. Check 2 enforces >= 200 scored tokens (configurable) and reports exact token counts
     alongside match counts and agreement rates.
  5. Check 5 cut-equivalence test uses greedy decoding (temperature=0.0, topP=1.0) to
     isolate cap behavior from sampling variance.
  6. Check 5 baseline tolerance is tightened (default 0.05) and runs are explicitly
     labeled as dev_smoke vs powered confirmation.
  7. Generations stopping short of cap without EOS are graded as INCOMPLETE_NO_EOS,
     not COMPLETED_WRONG / finished.
  8. Answer matching explicitly probes and logs LaTeX parser availability
     (latex_parser_available, latex_parser_error, parser_fallback_count) instead of
     silently falling back.
  9. rollback.sh uses shlex.quote instead of JSON quoting.
 10. Touched shards are patched and hashed in a single streaming pass (no double read).

Stops closed on the first violated invariant and emits machine-readable receipts:
  - <out_dir>/stage2_receipt.json
  - <out_dir>/first_divergence.json
  - <out_dir>/patch_dt_bias_p05/{patch.safetensors, patch_manifest.json, rollback.sh}
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from typing import Any, Callable, Literal

import numpy as np

Outcome = Literal["CORRECT", "COMPLETED_WRONG", "CAPPED", "INCOMPLETE_NO_EOS"]
Backend = Literal["pytorch", "doppler"]
OUTCOME_ORDER: tuple[Outcome, Outcome, Outcome, Outcome] = (
    "CORRECT",
    "COMPLETED_WRONG",
    "CAPPED",
    "INCOMPLETE_NO_EOS",
)
CAPS_DEFAULT: tuple[int, ...] = (4096, 8192, 16384, 32768)

# Qwen/Qwen3.5-27B architectural constants (to be verified against pinned checkpoint files)
EXPECTED_NUM_LAYERS = 64
EXPECTED_LINEAR_ATTN_LAYERS = 48  # l % 4 != 3
EXPECTED_FULL_ATTN_LAYERS = 16  # l % 4 == 3
EXPECTED_QWEN35_27B_SHARDS = 11
EXPECTED_QWEN35_27B_TENSORS = 1199
DT_BIAS_DELTA = 0.5
# Every published Qwen/Qwen3.5-27B revision stores linear_attn.dt_bias in BF16
# (checked 2026-12-10 on b7ca741b and 81a287ca). The edit is applied in F32 and
# rounded back to the stored dtype so the shard layout stays identical.
EXPECTED_DT_BIAS_DTYPE = "BF16"
DT_BIAS_ITEMSIZE = {"F32": 4, "BF16": 2}
SANITY_NEW_TOKENS = 256
MIN_PARITY_SCORED_TOKENS_DEFAULT = 200
DEFAULT_BASELINE_ACC_TOLERANCE = 0.05
POWERED_MIN_PROBLEMS = 100
STREAM_CHUNK_BYTES = 8 * 1024 * 1024


class GateFailure(RuntimeError):
    """Raised when a Stage 2 hard stop-gate fails."""


def sha256_file(path: Path, chunk_size: int = STREAM_CHUNK_BYTES) -> str:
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


def write_minimal_f32_safetensors(
    path: Path, tensors: dict[str, np.ndarray], metadata: dict[str, str]
) -> None:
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


def decode_dt_bias(raw: bytes, dtype: str, shape: list[int]) -> np.ndarray:
    """Stored dt_bias bytes to float32, exactly."""
    if dtype == "F32":
        return np.frombuffer(raw, dtype="<f4").copy().reshape(shape)
    if dtype == "BF16":
        u16 = np.frombuffer(raw, dtype="<u2").astype(np.uint32)
        return (u16 << 16).view(np.float32).reshape(shape).copy()
    raise GateFailure(f"Unsupported dt_bias dtype {dtype}")


def encode_dt_bias(values_f32: np.ndarray, dtype: str) -> bytes:
    """float32 to stored bytes; BF16 rounds to nearest, ties to even."""
    v = np.ascontiguousarray(values_f32, dtype="<f4")
    if dtype == "F32":
        return v.tobytes()
    if dtype == "BF16":
        if not np.all(np.isfinite(v)):
            raise GateFailure("Non-finite dt_bias value before BF16 rounding")
        u32 = v.view(np.uint32).astype(np.uint64)
        rounded = (u32 + 0x7FFF + ((u32 >> 16) & 1)) >> 16
        return rounded.astype("<u2").tobytes()
    raise GateFailure(f"Unsupported dt_bias dtype {dtype}")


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
    expected_dt_bias_dtype: str = EXPECTED_DT_BIAS_DTYPE,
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
    dt_pat = re.compile(
        r"^model\.(?:language_model\.)?layers\.(\d+)\.linear_attn\.dt_bias$"
    )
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
                if dtype != expected_dt_bias_dtype:
                    raise GateFailure(
                        f"{t_name} has dtype={dtype}, expected {expected_dt_bias_dtype} "
                        "(the dtype the published checkpoint stores)."
                    )
                expected_nbytes = DT_BIAS_ITEMSIZE[dtype] * math.prod(shape)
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
    expected_layers = [
        layer for layer in range(EXPECTED_NUM_LAYERS) if (layer % 4) != 3
    ]

    if not allow_nonstandard_shard_count:
        if (
            len(locations) != EXPECTED_LINEAR_ATTN_LAYERS
            or found_layers != expected_layers
        ):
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
        "dt_bias_dtype": expected_dt_bias_dtype,
        "dt_bias_shape": locations[0].shape,
        "shard_sha256": shard_hashes,
    }
    return receipt, locations


# ---------------------------------------------------------------------------
# Single-Pass Binary-Exact Delta Patcher & Overlay Builder (Zero Base Mutation)
# ---------------------------------------------------------------------------


def _stream_copy_exact(
    src_f: Any,
    dst_f: Any,
    nbytes: int,
    src_hasher: Any,
    dst_hasher: Any,
    chunk_size: int = STREAM_CHUNK_BYTES,
) -> None:
    remaining = nbytes
    while remaining > 0:
        chunk = src_f.read(min(chunk_size, remaining))
        if not chunk:
            raise GateFailure("Unexpected EOF while streaming shard bytes")
        src_hasher.update(chunk)
        dst_hasher.update(chunk)
        dst_f.write(chunk)
        remaining -= len(chunk)


def patch_shard_single_pass(
    src_shard: Path,
    dst_shard: Path,
    shard_locs: list[DtBiasLocation],
    expected_base_sha256: str,
    delta_f32: np.float32,
    chunk_size: int = STREAM_CHUNK_BYTES,
) -> tuple[str, dict[str, np.ndarray], float, float, dict[str, Any]]:
    """
    Reads src_shard once in a single streaming pass, writes dst_shard with only
    target dt_bias byte ranges modified, and simultaneously verifies the source
    SHA-256 and computes the patched SHA-256.
    """
    file_size = src_shard.stat().st_size
    ordered_locs = sorted(shard_locs, key=lambda x: x.data_start)

    prev_end = 0
    for loc in ordered_locs:
        if (
            loc.data_start < prev_end
            or loc.data_end > file_size
            or loc.data_end <= loc.data_start
        ):
            raise GateFailure(
                f"Invalid or overlapping tensor byte range on {loc.tensor_name}: "
                f"[{loc.data_start}, {loc.data_end}) in file_size={file_size}"
            )
        prev_end = loc.data_end

    src_hasher = hashlib.sha256()
    dst_hasher = hashlib.sha256()
    delta_tensors: dict[str, np.ndarray] = {}
    l2_sq_sum = 0.0
    max_abs_delta = 0.0
    rounding = {
        "scalars": 0,
        "exact": 0,
        "max_abs_rounding_error": 0.0,
        "realized_sum": 0.0,
        "realized_min": math.inf,
        "realized_max": -math.inf,
    }

    cursor = 0
    with src_shard.open("rb") as src_f, dst_shard.open("wb") as dst_f:
        for loc in ordered_locs:
            gap = loc.data_start - cursor
            if gap > 0:
                _stream_copy_exact(
                    src_f, dst_f, gap, src_hasher, dst_hasher, chunk_size
                )
                cursor += gap

            span = loc.data_end - loc.data_start
            raw = src_f.read(span)
            if len(raw) != span:
                raise GateFailure(
                    f"Truncated read on {loc.tensor_name} in {src_shard.name}"
                )
            src_hasher.update(raw)

            before = decode_dt_bias(raw, loc.dtype, loc.shape)
            after_bytes = encode_dt_bias(before + delta_f32, loc.dtype)
            after = decode_dt_bias(after_bytes, loc.dtype, loc.shape)
            diff = after - before
            err = np.abs(diff.astype(np.float64) - float(delta_f32))
            rounding["scalars"] += int(diff.size)
            rounding["exact"] += int(np.sum(err == 0.0))
            rounding["max_abs_rounding_error"] = max(
                rounding["max_abs_rounding_error"], float(err.max())
            )
            rounding["realized_sum"] += float(diff.astype(np.float64).sum())
            rounding["realized_min"] = min(rounding["realized_min"], float(diff.min()))
            rounding["realized_max"] = max(rounding["realized_max"], float(diff.max()))
            l2_sq_sum += float(np.sum(diff.astype(np.float64) ** 2))
            max_abs_delta = max(max_abs_delta, float(np.max(np.abs(diff))))
            delta_tensors[loc.tensor_name] = diff

            if len(after_bytes) != span:
                raise GateFailure(f"Patched byte length mismatch on {loc.tensor_name}")
            dst_hasher.update(after_bytes)
            dst_f.write(after_bytes)
            cursor += span

        tail = file_size - cursor
        if tail > 0:
            _stream_copy_exact(src_f, dst_f, tail, src_hasher, dst_hasher, chunk_size)
            cursor += tail

    if src_hasher.hexdigest() != expected_base_sha256:
        raise GateFailure(
            f"CRITICAL: Base shard {src_shard.name} hash changed during single-pass patch "
            f"(expected {expected_base_sha256}, observed {src_hasher.hexdigest()})"
        )
    if dst_shard.stat().st_size != file_size:
        raise GateFailure(
            f"Shard length changed after single-pass patch: {src_shard.name}"
        )

    return dst_hasher.hexdigest(), delta_tensors, l2_sq_sum, max_abs_delta, rounding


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

    # Hardlink (or read-only symlink fallback) every untouched file; stream-patch touched shards once.
    for item in base_model_dir.iterdir():
        if not item.is_file():
            continue
        if item.name in touched_by_shard:
            continue
        dst = overlay_model_dir / item.name
        try:
            os.link(item, dst)
        except OSError:
            os.symlink(item.resolve(), dst)

    delta_tensors: dict[str, np.ndarray] = {}
    patched_shard_hashes: dict[str, str] = {}
    delta_f32 = np.float32(delta)
    l2_sq_sum = 0.0
    max_abs_delta = 0.0
    rounding_parts: list[dict[str, Any]] = []

    for shard_name, shard_locs in sorted(touched_by_shard.items()):
        src_shard = base_model_dir / shard_name
        dst_shard = overlay_model_dir / shard_name
        patched_sha, shard_deltas, shard_l2_sq, shard_max, shard_round = (
            patch_shard_single_pass(
                src_shard=src_shard,
                dst_shard=dst_shard,
                shard_locs=shard_locs,
                expected_base_sha256=base_shard_hashes[shard_name],
                delta_f32=delta_f32,
            )
        )
        patched_shard_hashes[shard_name] = patched_sha
        delta_tensors.update(shard_deltas)
        l2_sq_sum += shard_l2_sq
        max_abs_delta = max(max_abs_delta, shard_max)
        rounding_parts.append(shard_round)

    patch_st_path = patch_out_dir / "patch.safetensors"
    write_minimal_f32_safetensors(
        patch_st_path,
        delta_tensors,
        metadata={"edit_kind": "additive_delta", "dt_bias_delta": str(delta)},
    )
    patch_sha = sha256_file(patch_st_path)

    overlay_q = shlex.quote(str(overlay_model_dir.resolve()))
    base_q = shlex.quote(str(base_model_dir.resolve()))
    rollback_sh = patch_out_dir / "rollback.sh"
    rollback_sh.write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        f"rm -rf -- {overlay_q}\n"
        f"printf 'Removed patched overlay; immutable base remains at %s\\n' {base_q}\n",
        encoding="utf-8",
    )
    rollback_sh.chmod(0o755)

    n_scalars = sum(r["scalars"] for r in rounding_parts)
    stored_dtypes = sorted({loc.dtype for loc in locations})
    manifest = {
        "delta_scalar": delta,
        "stored_dtype": stored_dtypes[0] if len(stored_dtypes) == 1 else stored_dtypes,
        "delta_applied_as": "base decoded to F32, plus delta in F32, rounded to stored dtype (nearest, ties to even)",
        "rounding": {
            "scalars": n_scalars,
            "exactly_plus_delta": sum(r["exact"] for r in rounding_parts),
            "max_abs_patched_minus_base_plus_delta": max(
                (r["max_abs_rounding_error"] for r in rounding_parts), default=0.0
            ),
            "realized_delta_min": min(
                (r["realized_min"] for r in rounding_parts), default=0.0
            ),
            "realized_delta_max": max(
                (r["realized_max"] for r in rounding_parts), default=0.0
            ),
            "realized_delta_mean": (
                sum(r["realized_sum"] for r in rounding_parts) / n_scalars
            )
            if n_scalars
            else 0.0,
        },
        "patch_mode": "single_pass_stream",
        "touched_tensor_count": len(locations),
        "touched_tensors": [loc.tensor_name for loc in locations],
        "touched_shards": sorted(touched_by_shard.keys()),
        "patch_safetensors_sha256": patch_sha,
        "l2_norm": math.sqrt(l2_sq_sum),
        "max_abs_delta": max_abs_delta,
        "base_shard_sha256": {
            k: base_shard_hashes[k] for k in sorted(touched_by_shard)
        },
        "patched_shard_sha256": patched_shard_hashes,
        "overlay_model_dir": str(overlay_model_dir.resolve()),
    }
    (patch_out_dir / "patch_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    return manifest


# ---------------------------------------------------------------------------
# Doppler Subprocess Client & Reference Logit Math
# ---------------------------------------------------------------------------


def build_claim_boundary(backend: Backend) -> dict[str, Any]:
    if backend == "pytorch":
        return {
            "backend": "pytorch",
            "qualifies_doppler": False,
            "statement": (
                "PyTorch-first Stage 2 run supports the research question ONLY and does NOT "
                "qualify Doppler. Qwen3.5-27B conversion and Doppler's full-logits scorer "
                "interface remain hard gates for any Doppler claim."
            ),
        }
    return {
        "backend": "doppler",
        "qualifies_doppler": True,
        "statement": (
            "Doppler Stage 2 run includes Gate 2 PyTorch-vs-Doppler reference parity and "
            "evaluates Doppler serving compatibility."
        ),
    }


class PyTorchWorkerProcess:
    """Fresh isolated PyTorch subprocess speaking the same JSONL RPC as DopplerBridgeProcess."""

    def __init__(self, model_dir: Path):
        cmd = [
            sys.executable,
            str(Path(__file__).resolve()),
            "--pytorch-worker",
            "--model-dir",
            str(model_dir),
        ]
        self._errf = tempfile.TemporaryFile("w+")
        self.proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self._errf,
            text=True,
            bufsize=1,
        )
        assert self.proc.stdout is not None
        banner_line = self.proc.stdout.readline()
        if not banner_line:
            raise GateFailure(f"PyTorch worker failed to start: {self._stderr_tail()}")
        self.banner = json.loads(banner_line)
        if not self.banner.get("ready"):
            raise GateFailure(
                f"PyTorch worker returned non-ready banner: {self.banner}"
            )
        self._req_id = 0

    def request(self, cmd: str, params: dict[str, Any] | None = None) -> Any:
        self._req_id += 1
        payload = {"id": self._req_id, "cmd": cmd, "params": params or {}}
        assert self.proc.stdin is not None and self.proc.stdout is not None
        self.proc.stdin.write(json.dumps(payload) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise GateFailure(f"PyTorch worker EOF on {cmd}: {self._stderr_tail()}")
        resp = json.loads(line)
        if not resp.get("ok"):
            raise GateFailure(f"PyTorch worker error on {cmd}: {resp.get('error')}")
        return resp.get("data")

    def _stderr_tail(self, limit: int = 4000) -> str:
        self._errf.flush()
        self._errf.seek(0)
        return self._errf.read()[-limit:]

    def close(self) -> None:
        if self.proc.poll() is None:
            try:
                self.request("shutdown")
            except Exception:
                self.proc.kill()
            self.proc.wait(timeout=15)
        self._errf.close()


def run_pytorch_worker(model_dir: Path) -> int:
    """Isolated PyTorch reference worker process for Gate 3, Gate 4, and Gate 5."""
    import torch
    from transformers import (
        AutoConfig,
        AutoModelForCausalLM,
        AutoModelForImageTextToText,
    )

    cfg = AutoConfig.from_pretrained(model_dir, trust_remote_code=True)
    loader = (
        AutoModelForImageTextToText
        if hasattr(cfg, "vision_config")
        else AutoModelForCausalLM
    )
    model = loader.from_pretrained(
        model_dir,
        torch_dtype="auto",
        device_map="auto",
        trust_remote_code=True,
    )
    model.eval()

    # Verify dt_bias tensors load in the stored dtype with torch_dtype="auto"
    want = {"F32": torch.float32, "BF16": torch.bfloat16}[EXPECTED_DT_BIAS_DTYPE]
    non_f32_dt_bias = [
        name
        for name, param in model.named_parameters()
        if name.endswith("linear_attn.dt_bias") and param.dtype != want
    ]
    if non_f32_dt_bias:
        sys.stdout.write(
            json.dumps(
                {
                    "ready": False,
                    "error": f"dt_bias not {EXPECTED_DT_BIAS_DTYPE} after load: {non_f32_dt_bias[:4]}",
                }
            )
            + "\n"
        )
        sys.stdout.flush()
        return 1

    sys.stdout.write(
        json.dumps(
            {
                "ready": True,
                "backend": "pytorch",
                "supportsInSessionOverlay": False,
                "dtBiasDtypeVerified": EXPECTED_DT_BIAS_DTYPE,
            }
        )
        + "\n"
    )
    sys.stdout.flush()

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        req_id = req.get("id")
        cmd = req.get("cmd")
        params = req.get("params", {})
        try:
            if cmd == "shutdown":
                sys.stdout.write(
                    json.dumps({"id": req_id, "ok": True, "data": {}}) + "\n"
                )
                sys.stdout.flush()
                break
            if cmd == "score_tokens":
                toks = [int(t) for t in params["tokenIds"]]
                with torch.no_grad():
                    inp = torch.tensor([toks], dtype=torch.long, device=model.device)
                    logits = (
                        model(input_ids=inp, use_cache=False)
                        .logits[0, :-1, :]
                        .to(torch.float32)
                    )
                    log_probs = torch.log_softmax(logits, dim=-1)
                    target_ids = torch.tensor(
                        toks[1:], dtype=torch.long, device=logits.device
                    )
                    target_lp = log_probs.gather(-1, target_ids.unsqueeze(-1)).squeeze(
                        -1
                    )
                    data: dict[str, Any] = {
                        "vocabSize": int(logits.shape[-1]),
                        "targetLogprobs": target_lp.cpu().tolist(),
                    }
                    out_path = params.get("outLogitsPath")
                    if out_path:
                        np.ascontiguousarray(logits.cpu().numpy(), dtype="<f4").tofile(
                            out_path
                        )
                sys.stdout.write(
                    json.dumps({"id": req_id, "ok": True, "data": data}) + "\n"
                )
                sys.stdout.flush()
            elif cmd == "generate":
                prompt_ids = [int(t) for t in params["promptTokenIds"]]
                max_new = int(params["maxNewTokens"])
                temp = float(params.get("temperature", 0.0))
                top_p = float(params.get("topP", 1.0))
                seed = int(params.get("seed", 0))
                eos_ids = [int(x) for x in params.get("eosTokenIds", [])]
                torch.manual_seed(seed)
                if torch.cuda.is_available():
                    torch.cuda.manual_seed_all(seed)
                with torch.no_grad():
                    inp = torch.tensor(
                        [prompt_ids], dtype=torch.long, device=model.device
                    )
                    gen_kwargs: dict[str, Any] = {
                        "max_new_tokens": max_new,
                        "do_sample": temp > 0.0,
                        "use_cache": True,
                    }
                    if temp > 0.0:
                        gen_kwargs["temperature"] = temp
                        gen_kwargs["top_p"] = top_p
                    if eos_ids:
                        gen_kwargs["eos_token_id"] = (
                            eos_ids if len(eos_ids) > 1 else eos_ids[0]
                        )
                    out = model.generate(input_ids=inp, **gen_kwargs)
                new_ids = out[0, len(prompt_ids) :].cpu().tolist()
                hit_eos = bool(new_ids and new_ids[-1] in set(eos_ids))
                sys.stdout.write(
                    json.dumps(
                        {
                            "id": req_id,
                            "ok": True,
                            "data": {"outputTokenIds": new_ids, "hitEos": hit_eos},
                        }
                    )
                    + "\n"
                )
                sys.stdout.flush()
            else:
                raise ValueError(f"Unknown worker command: {cmd}")
        except Exception as exc:
            sys.stdout.write(
                json.dumps(
                    {"id": req_id, "ok": False, "error": f"{type(exc).__name__}: {exc}"}
                )
                + "\n"
            )
            sys.stdout.flush()
    return 0


class DopplerBridgeProcess:
    def __init__(
        self,
        bridge_mjs: Path,
        model_dir: Path,
        cache_dir: Path,
        doppler_entry: str | None = None,
    ):
        cmd = [
            "node",
            str(bridge_mjs),
            "--model-dir",
            str(model_dir),
            "--cache-dir",
            str(cache_dir),
        ]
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
            raise GateFailure(
                f"Doppler bridge returned non-ready banner: {self.banner}"
            )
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
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """
    Computes exact full-vocab forward KL(P_ref || P_doppler), top-1 agreement,
    exact scored/matched token counts, and first-divergence diagnostics.
    """
    if ref_logits_f32.shape != dop_logits_f32.shape:
        raise GateFailure(
            f"Logit shape mismatch: ref={ref_logits_f32.shape} vs dop={dop_logits_f32.shape}"
        )
    if not np.all(np.isfinite(ref_logits_f32)) or not np.all(
        np.isfinite(dop_logits_f32)
    ):
        raise GateFailure(f"Non-finite logits detected on {prompt_id}")

    ref64 = ref_logits_f32.astype(np.float64)
    dop64 = dop_logits_f32.astype(np.float64)

    ref_max = np.max(ref64, axis=-1, keepdims=True)
    dop_max = np.max(dop64, axis=-1, keepdims=True)
    ref_lse = np.log(np.sum(np.exp(ref64 - ref_max), axis=-1, keepdims=True)) + ref_max
    dop_lse = np.log(np.sum(np.exp(dop64 - dop_max), axis=-1, keepdims=True)) + dop_max

    log_p = ref64 - ref_lse
    log_q = dop64 - dop_lse
    p = np.exp(log_p)

    per_token_kl = np.sum(p * (log_p - log_q), axis=-1)
    ref_top1 = np.argmax(ref64, axis=-1)
    dop_top1 = np.argmax(dop64, axis=-1)
    matches = ref_top1 == dop_top1
    num_tokens = int(ref64.shape[0])
    num_matches = int(np.sum(matches))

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
            "ref_top5": [
                {"token_id": int(t), "logit": float(ref64[idx, t])} for t in r_top5
            ],
            "doppler_top5": [
                {"token_id": int(t), "logit": float(dop64[idx, t])} for t in d_top5
            ],
        }

    metrics: dict[str, Any] = {
        "prompt_id": prompt_id,
        "num_tokens": num_tokens,
        "num_top1_matches": num_matches,
        "num_top1_mismatches": num_tokens - num_matches,
        "mean_kl": float(np.mean(per_token_kl)),
        "max_kl": float(np.max(per_token_kl)),
        "top1_agreement": float(num_matches / num_tokens),
    }
    return metrics, first_div


def evaluate_parity_gate(
    parity_summaries: list[dict[str, Any]],
    min_scored_tokens: int = MIN_PARITY_SCORED_TOKENS_DEFAULT,
    allow_short_canaries: bool = False,
    max_mean_kl: float = 1e-4,
    min_top1_agreement: float = 0.995,
) -> dict[str, Any]:
    total_tokens = sum(int(x["num_tokens"]) for x in parity_summaries)
    total_matches = sum(int(x["num_top1_matches"]) for x in parity_summaries)
    weighted_mean_kl = float(
        sum(float(x["mean_kl"]) * int(x["num_tokens"]) for x in parity_summaries)
        / total_tokens
    )
    overall_top1 = float(total_matches / total_tokens)
    min_canary_top1 = float(min(float(x["top1_agreement"]) for x in parity_summaries))

    if not allow_short_canaries and total_tokens < min_scored_tokens:
        raise GateFailure(
            f"Gate 2 Parity Underpowered: scored {total_tokens} tokens across "
            f"{len(parity_summaries)} canaries, require >= {min_scored_tokens} "
            f"(overall_top1={total_matches}/{total_tokens}={overall_top1:.4f})"
        )
    if weighted_mean_kl >= max_mean_kl or overall_top1 < min_top1_agreement:
        raise GateFailure(
            f"Gate 2 Reference Parity Failed: weighted_mean_kl={weighted_mean_kl:.3e} "
            f"(limit <{max_mean_kl:.1e}), overall_top1={total_matches}/{total_tokens}="
            f"{overall_top1:.4f} (limit >={min_top1_agreement:.4f})"
        )

    return {
        "passed": True,
        "total_scored_tokens": total_tokens,
        "total_top1_matches": total_matches,
        "total_top1_mismatches": total_tokens - total_matches,
        "min_scored_tokens_required": min_scored_tokens,
        "short_canary_override": allow_short_canaries,
        "weighted_mean_kl": weighted_mean_kl,
        "overall_top1_agreement": overall_top1,
        "min_canary_top1_agreement": min_canary_top1,
        "canaries": parity_summaries,
    }


# ---------------------------------------------------------------------------
# Gate 3: Resident Linear-Attention State-Reset (4 Orders incl. Overlay Reset)
# ---------------------------------------------------------------------------


def evaluate_state_reset_drifts(
    cold_logprobs: list[float],
    after_long_logprobs: list[float],
    after_short_gen_logprobs: list[float],
    after_overlay_reset_logprobs: list[float] | None = None,
    require_overlay_reset: bool = False,
    tol: float = 1e-6,
) -> dict[str, Any]:
    if require_overlay_reset and after_overlay_reset_logprobs is None:
        raise GateFailure(
            "Gate 3 State-Reset Failed: 4th order (in-session overlay reset) required "
            "but session did not provide overlay-reset logprobs."
        )

    cold = np.asarray(cold_logprobs, dtype=np.float64)
    drifts: dict[str, float] = {
        "order2_after_long_prefill_to_probe": float(
            np.max(np.abs(np.asarray(after_long_logprobs, dtype=np.float64) - cold))
        ),
        "order3_after_short_generate_to_probe": float(
            np.max(
                np.abs(np.asarray(after_short_gen_logprobs, dtype=np.float64) - cold)
            )
        ),
    }
    overlay_checked = after_overlay_reset_logprobs is not None
    if after_overlay_reset_logprobs is not None:
        drifts["order4_after_in_session_overlay_reset"] = float(
            np.max(
                np.abs(
                    np.asarray(after_overlay_reset_logprobs, dtype=np.float64) - cold
                )
            )
        )

    worst_case, worst_val = max(drifts.items(), key=lambda kv: kv[1])
    if not np.isfinite(worst_val) or worst_val > tol:
        raise GateFailure(
            f"Linear-attention state-reset leak in '{worst_case}': "
            f"max_abs_logprob_drift={worst_val:.3e} exceeds {tol:.1e}"
        )
    return {
        "passed": True,
        "orders_checked": 4 if overlay_checked else 3,
        "overlay_reset_checked": overlay_checked,
        "overlay_reset_status": "checked" if overlay_checked else "skipped_unsupported",
        "probe_token_count": int(cold.shape[0]),
        "max_abs_drifts": drifts,
        "tolerance": tol,
    }


# ---------------------------------------------------------------------------
# Gate 4: Sequential Fresh-Process Patch Reload Parity (No Dual 27B Load)
# ---------------------------------------------------------------------------


def run_gate4_sequential_reload(
    open_patched_process: Callable[[str], Any],
    score_canary_fn: Callable[[Any], np.ndarray],
    base_c0_logits: np.ndarray,
    reload_tol: float = 1e-6,
    min_shift_vs_base: float = 1e-3,
) -> dict[str, Any]:
    """
    Loads the patched checkpoint in two fresh processes strictly sequentially:
    process 1 is closed before process 2 is opened, preventing dual 27B VRAM load.
    """
    p_proc1 = open_patched_process("cache_patch_p1")
    try:
        p1_logits = score_canary_fn(p_proc1)
    finally:
        p_proc1.close()

    p_proc2 = open_patched_process("cache_patch_p2")
    try:
        p2_logits = score_canary_fn(p_proc2)
    finally:
        p_proc2.close()

    reload_max_diff = float(np.max(np.abs(p1_logits - p2_logits)))
    shift_vs_base = float(np.max(np.abs(p1_logits - base_c0_logits)))
    if reload_max_diff > reload_tol:
        raise GateFailure(
            f"Fresh-process patch reload diverged: max_abs_diff={reload_max_diff:.3e} "
            f"(limit <={reload_tol:.1e})"
        )
    if shift_vs_base <= min_shift_vs_base:
        raise GateFailure(
            f"Patched dt_bias+=0.5 produced near-zero logit change ({shift_vs_base:.3e}); "
            "runtime likely served an unpatched cache or ignored the patched dt_bias."
        )
    return {
        "passed": True,
        "sequential_process_isolation": True,
        "fresh_process_reload_max_abs_diff": reload_max_diff,
        "max_abs_logit_shift_vs_base": shift_vs_base,
    }


def sanity_request(prompt_ids: list[int], eos_ids: list[int]) -> dict[str, Any]:
    return {
        "promptTokenIds": prompt_ids,
        "maxNewTokens": SANITY_NEW_TOKENS,
        "temperature": 0.0,
        "topP": 1.0,
        "seed": 777,
        "eosTokenIds": eos_ids,
    }


def compare_sanity_generations(
    base_ids: list[int],
    patched_ids: list[int],
    decode: Callable[[list[int]], str] | None = None,
) -> dict[str, Any]:
    """Greedy base vs patched output on one prompt. Records, never gates."""
    first_diff: int | None = None
    for i in range(max(len(base_ids), len(patched_ids))):
        a = base_ids[i] if i < len(base_ids) else None
        b = patched_ids[i] if i < len(patched_ids) else None
        if a != b:
            first_diff = i
            break
    out: dict[str, Any] = {
        "max_new_tokens": SANITY_NEW_TOKENS,
        "temperature": 0.0,
        "base_tokens": len(base_ids),
        "patched_tokens": len(patched_ids),
        "identical": first_diff is None,
        "first_differing_token_index": first_diff,
    }
    if decode is not None:
        out["base_text"] = decode(base_ids)
        out["patched_text"] = decode(patched_ids)
    return out


# ---------------------------------------------------------------------------
# Gate 5: Balanced \boxed{} Grading, Explicit Parser Telemetry & 4x4 Slicer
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


def probe_latex_parser() -> tuple[bool, str | None]:
    """Explicitly tests whether sympy's LaTeX parser (including antlr4) can execute."""
    try:
        import sympy as sp
        from sympy.parsing.latex import parse_latex

        parsed = parse_latex(r"\frac{1}{2}")
        _ = sp.simplify(parsed - sp.Rational(1, 2))
        return True, None
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"


@dataclass(frozen=True)
class AnswerMatchResult:
    matched: bool
    method: str
    latex_parser_available: bool
    latex_parser_error: str | None


def answers_equivalent(
    pred: str | None,
    gold: str,
    latex_status: tuple[bool, str | None] | None = None,
) -> AnswerMatchResult:
    available, err = latex_status if latex_status is not None else probe_latex_parser()
    if pred is None:
        return AnswerMatchResult(False, "no_pred", available, err)

    np_pred = normalize_math_answer(pred)
    np_gold = normalize_math_answer(gold)
    if np_pred == np_gold:
        return AnswerMatchResult(True, "exact_normalized", available, err)

    if not available:
        return AnswerMatchResult(False, "fallback_exact_only", False, err)

    try:
        import sympy as sp
        from sympy.parsing.latex import parse_latex

        diff = sp.simplify(parse_latex(np_pred) - parse_latex(np_gold))
        return AnswerMatchResult(bool(diff == 0), "sympy_latex", True, None)
    except Exception as exc:
        return AnswerMatchResult(
            False, "sympy_latex_parse_error", True, f"{type(exc).__name__}: {exc}"
        )


@dataclass
class Trajectory32k:
    problem_id: str
    draw_id: int
    gold_answer: str
    token_ids: list[int]
    hit_eos_at_32k: bool


@dataclass(frozen=True)
class PrefixClassification:
    outcome: Outcome
    extracted_boxed: str | None
    match_result: AnswerMatchResult | None


def classify_prefix_at_cap(
    traj: Trajectory32k,
    cap: int,
    decode_fn: Callable[[list[int]], str],
    latex_status: tuple[bool, str | None] | None = None,
) -> PrefixClassification:
    """
    Exact causal prefix-slicing rule:
    - If len(token_ids) > cap, or (len(token_ids) == cap and not hit_eos_at_32k) -> CAPPED.
    - If len(token_ids) < cap and not hit_eos_at_32k -> INCOMPLETE_NO_EOS (stopped short
      without EOS; NOT graded as finished).
    - Otherwise, terminated with EOS at len(token_ids) <= cap -> grade final \\boxed{}.
    """
    n = len(traj.token_ids)
    if n > cap or (n == cap and not traj.hit_eos_at_32k):
        return PrefixClassification("CAPPED", None, None)
    if not traj.hit_eos_at_32k:
        return PrefixClassification("INCOMPLETE_NO_EOS", None, None)
    text = decode_fn(traj.token_ids)
    pred = extract_last_boxed(text)
    match = answers_equivalent(pred, traj.gold_answer, latex_status=latex_status)
    outcome: Outcome = "CORRECT" if match.matched else "COMPLETED_WRONG"
    return PrefixClassification(outcome, pred, match)


def build_transition_report(
    base_trajs: list[Trajectory32k],
    patched_trajs: list[Trajectory32k],
    decode_fn: Callable[[list[int]], str],
    caps: tuple[int, ...] = CAPS_DEFAULT,
    latex_status: tuple[bool, str | None] | None = None,
) -> dict[str, Any]:
    if len(base_trajs) != len(patched_trajs):
        raise GateFailure("Mismatched trajectory counts between Base and Patched")
    if not base_trajs:
        raise GateFailure("Cannot build transition report from zero trajectories")

    resolved_latex = latex_status if latex_status is not None else probe_latex_parser()
    latex_available, latex_error = resolved_latex

    by_key_patched = {(t.problem_id, t.draw_id): t for t in patched_trajs}
    total = len(base_trajs)
    reports: dict[str, Any] = {}

    for cap in caps:
        matrix: dict[str, dict[str, int]] = {
            r: {c: 0 for c in OUTCOME_ORDER} for r in OUTCOME_ORDER
        }
        base_missing_boxed = 0
        patched_missing_boxed = 0
        parser_fallback_count = 0

        for b_traj in base_trajs:
            key = (b_traj.problem_id, b_traj.draw_id)
            if key not in by_key_patched:
                raise GateFailure(f"Missing paired patched trajectory for {key}")
            p_traj = by_key_patched[key]
            b_cls = classify_prefix_at_cap(
                b_traj, cap, decode_fn, latex_status=resolved_latex
            )
            p_cls = classify_prefix_at_cap(
                p_traj, cap, decode_fn, latex_status=resolved_latex
            )
            matrix[b_cls.outcome][p_cls.outcome] += 1

            if (
                b_cls.outcome in ("CORRECT", "COMPLETED_WRONG")
                and b_cls.extracted_boxed is None
            ):
                base_missing_boxed += 1
            if (
                p_cls.outcome in ("CORRECT", "COMPLETED_WRONG")
                and p_cls.extracted_boxed is None
            ):
                patched_missing_boxed += 1
            for cls_res in (b_cls, p_cls):
                if (
                    cls_res.match_result
                    and cls_res.match_result.method == "fallback_exact_only"
                ):
                    parser_fallback_count += 1

        b_corr = sum(matrix["CORRECT"].values())
        b_cap = sum(matrix["CAPPED"].values())
        b_inc = sum(matrix["INCOMPLETE_NO_EOS"].values())
        b_comp = total - b_cap - b_inc

        p_corr = sum(matrix[r]["CORRECT"] for r in OUTCOME_ORDER)
        p_cap = sum(matrix[r]["CAPPED"] for r in OUTCOME_ORDER)
        p_inc = sum(matrix[r]["INCOMPLETE_NO_EOS"] for r in OUTCOME_ORDER)
        p_comp = total - p_cap - p_inc

        b_only_right = total_row_minus_diag = (
            matrix["CORRECT"]["COMPLETED_WRONG"]
            + matrix["CORRECT"]["CAPPED"]
            + matrix["CORRECT"]["INCOMPLETE_NO_EOS"]
        )
        _ = total_row_minus_diag
        p_only_right = (
            matrix["COMPLETED_WRONG"]["CORRECT"]
            + matrix["CAPPED"]["CORRECT"]
            + matrix["INCOMPLETE_NO_EOS"]["CORRECT"]
        )

        uncap_net = matrix["CAPPED"]["CORRECT"] - matrix["CORRECT"]["CAPPED"]
        reasoning_net = (
            matrix["COMPLETED_WRONG"]["CORRECT"] - matrix["CORRECT"]["COMPLETED_WRONG"]
        )

        reports[str(cap)] = {
            "n_draws": total,
            "latex_parser_available": latex_available,
            "latex_parser_error": latex_error,
            "parser_fallback_count": parser_fallback_count,
            "base_accuracy": b_corr / total,
            "patched_accuracy": p_corr / total,
            "accuracy_delta": (p_corr - b_corr) / total,
            "base_capped_rate": b_cap / total,
            "patched_capped_rate": p_cap / total,
            "capped_rate_delta": (p_cap - b_cap) / total,
            "base_incomplete_no_eos_count": b_inc,
            "patched_incomplete_no_eos_count": p_inc,
            "base_completed_eos_count": b_comp,
            "patched_completed_eos_count": p_comp,
            "base_scorable_boxed_count": b_comp - base_missing_boxed,
            "patched_scorable_boxed_count": p_comp - patched_missing_boxed,
            "base_missing_boxed_count": base_missing_boxed,
            "patched_missing_boxed_count": patched_missing_boxed,
            "base_cond_acc_given_completed": (b_corr / b_comp) if b_comp else None,
            "patched_cond_acc_given_completed": (p_corr / p_comp) if p_comp else None,
            "discordant_patched_only_correct": p_only_right,
            "discordant_base_only_correct": b_only_right,
            "net_gain_from_uncapping_draws": uncap_net,
            "net_gain_on_completed_draws": reasoning_net,
            "matrix_4x4_base_rows_patched_cols": matrix,
        }
    return reports


def summarize_unchanged_noise_pilot(
    base_trajs_a: list[Trajectory32k],
    base_trajs_b: list[Trajectory32k],
    decode_fn: Callable[[list[int]], str],
    caps: tuple[int, ...] = CAPS_DEFAULT,
    latex_status: tuple[bool, str | None] | None = None,
) -> dict[str, Any]:
    """
    Summarizes unchanged-vs-unchanged variance across fresh seeds (Stage 2 step b).
    Uses the same 4x4 cap-cut accounting so noise spread is directly comparable to
    the base-vs-patched comparison.
    """
    by_cap = build_transition_report(
        base_trajs_a,
        base_trajs_b,
        decode_fn=decode_fn,
        caps=caps,
        latex_status=latex_status,
    )
    spread_by_cap: dict[str, Any] = {}
    for cap_str, rep in by_cap.items():
        spread_by_cap[cap_str] = {
            "n_draws": rep["n_draws"],
            "seed_set_a_accuracy": rep["base_accuracy"],
            "seed_set_b_accuracy": rep["patched_accuracy"],
            "abs_accuracy_spread": abs(rep["accuracy_delta"]),
            "signed_accuracy_delta": rep["accuracy_delta"],
            "seed_set_a_capped_rate": rep["base_capped_rate"],
            "seed_set_b_capped_rate": rep["patched_capped_rate"],
            "abs_capped_rate_spread": abs(rep["capped_rate_delta"]),
            "discordant_a_only_correct": rep["discordant_base_only_correct"],
            "discordant_b_only_correct": rep["discordant_patched_only_correct"],
            "matrix_4x4_seed_a_rows_seed_b_cols": rep[
                "matrix_4x4_base_rows_patched_cols"
            ],
        }
    return {"mode": "unchanged_vs_unchanged_fresh_seeds", "by_cap": spread_by_cap}


def validate_baseline_gate(
    base_16k_acc: float,
    n_problems: int,
    draws_per_problem: int,
    eval_tier: Literal["dev_smoke", "powered"],
    tolerance: float = DEFAULT_BASELINE_ACC_TOLERANCE,
    reference_acc: float = 0.572,
) -> dict[str, Any]:
    if eval_tier == "powered" and n_problems < POWERED_MIN_PROBLEMS:
        raise GateFailure(
            f"Gate 5 Config Error: eval_tier='powered' requires >= {POWERED_MIN_PROBLEMS} "
            f"problems, got {n_problems}."
        )
    if abs(base_16k_acc - reference_acc) > tolerance:
        raise GateFailure(
            f"Gate 5 Baseline Mismatch ({eval_tier}): 16k base accuracy={base_16k_acc:.3f} "
            f"outside {reference_acc:.3f} +/- {tolerance:.3f}"
        )
    return {
        "eval_tier": eval_tier,
        "is_powered_confirmation": eval_tier == "powered"
        and n_problems >= POWERED_MIN_PROBLEMS,
        "n_problems": n_problems,
        "draws_per_problem": draws_per_problem,
        "reference_16k_accuracy": reference_acc,
        "observed_16k_accuracy": base_16k_acc,
        "tolerance": tolerance,
        "scope_note": (
            "Powered confirmation run."
            if eval_tier == "powered"
            else "Development smoke check only; not a powered confirmation of a 6.6-point effect."
        ),
    }


# ---------------------------------------------------------------------------
# End-to-End Stage 2 Execution & Zero-GPU Self-Test
# ---------------------------------------------------------------------------


def run_reference_pytorch_canaries(
    model_dir: Path, canary_token_lists: list[list[int]], out_dir: Path
) -> list[Path]:
    """Runs isolated BF16 + FP32-gate reference prefill in PyTorch and dumps [T-1, V] f32 logits."""
    import torch
    from transformers import (
        AutoConfig,
        AutoModelForCausalLM,
        AutoModelForImageTextToText,
    )

    cfg = AutoConfig.from_pretrained(model_dir, trust_remote_code=True)
    loader = (
        AutoModelForImageTextToText
        if hasattr(cfg, "vision_config")
        else AutoModelForCausalLM
    )
    model = loader.from_pretrained(
        model_dir,
        torch_dtype="auto",
        device_map="auto",
        trust_remote_code=True,
    )
    model.eval()
    paths: list[Path] = []
    with torch.no_grad():
        for idx, toks in enumerate(canary_token_lists):
            inp = torch.tensor([toks], dtype=torch.long, device=model.device)
            logits = (
                model(input_ids=inp).logits[0, :-1, :].to(torch.float32).cpu().numpy()
            )
            p = out_dir / f"ref_canary_{idx}.f32"
            np.ascontiguousarray(logits, dtype="<f4").tofile(p)
            paths.append(p)
    del model
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return paths


def run_live_stage2(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    base_dir = Path(args.model_dir).resolve()
    bridge_mjs = Path(args.bridge_mjs).resolve()
    backend: Backend = args.backend

    def open_runtime_process(target_dir: Path, cache_tag: str) -> Any:
        if backend == "pytorch":
            return PyTorchWorkerProcess(target_dir)
        return DopplerBridgeProcess(
            bridge_mjs, target_dir, out_dir / cache_tag, args.doppler_entry
        )

    latex_status = probe_latex_parser()
    claim_boundary = build_claim_boundary(backend)
    receipt: dict[str, Any] = {
        "stage": "stage2_smoke",
        "backend": backend,
        "claim_boundary": claim_boundary,
        "eval_tier": args.eval_tier,
        "started_at_unix": time.time(),
        "latex_parser_available": latex_status[0],
        "latex_parser_error": latex_status[1],
        "gates": {},
    }
    first_divergences: list[dict[str, Any]] = []

    try:
        from transformers import AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained(base_dir, trust_remote_code=True)
        eos_ids = (
            [tokenizer.eos_token_id]
            if isinstance(tokenizer.eos_token_id, int)
            else list(tokenizer.eos_token_id)
        )

        # GATE 1: Checkpoint identity & stored-dtype (BF16) dt_bias verification
        g1, locations = verify_checkpoint_identity(base_dir, args.expected_index_sha256)
        receipt["gates"]["gate1_identity"] = {"passed": True, **g1}

        # Deterministic canary sequences totaling >= 200 scored tokens
        canary_texts = [
            (
                "Compute the exact value of \\int_0^1 \\frac{\\ln(1+x)}{1+x^2} dx. "
                "Start with the substitution x = \\tan(\\theta) for \\theta \\in [0, \\pi/4], "
                "simplify 1 + \\tan(\\theta) using the angle-addition identity, and evaluate "
                "the resulting definite integral step by step without skipping algebra.\n"
            ),
            (
                "Let A be a 3x3 matrix with eigenvalues 1, 2, 3. Find \\operatorname{tr}(A^4 - 2A^2 + I), "
                "and also compute \\det(A^2 + I) and the characteristic polynomial of A^2 - A. "
                "Verify every step using the spectral mapping theorem and show the final sum clearly.\n"
            ),
            (
                "Suppose a sequence satisfies a_0 = 1, a_1 = 3, and a_{n+2} = 4a_{n+1} - 3a_n + 2^n "
                "for all integers n >= 0. Derive the closed form for a_n, verify it for n = 0, 1, 2, 3, "
                "and determine the remainder when a_{20} is divided by 17.\n"
            ),
        ]
        canary_tokens = [
            tokenizer.encode(t, add_special_tokens=True) for t in canary_texts
        ]
        state_probe_c = tokenizer.encode(
            (
                "Prove that if p is prime and p > 3, then p^2 \\equiv 1 \\pmod{24}. "
                "Check residue classes modulo 3 and modulo 8 separately, then combine via "
                "the Chinese Remainder Theorem to conclude divisibility by 24."
            ),
            add_special_tokens=True,
        )
        poison_long = (
            tokenizer.encode(
                "Consider the sequence x_{n+1} = (x_n + 2/x_n)/2. ",
                add_special_tokens=False,
            )
            * 140
        )[:1536]
        sanity_prompt_ids = tokenizer.apply_chat_template(
            [{"role": "user", "content": "What is 17 * 23? Explain briefly."}],
            add_generation_prompt=True,
        )
        if hasattr(sanity_prompt_ids, "keys"):
            sanity_prompt_ids = sanity_prompt_ids["input_ids"]
        sanity_prompt_ids = [int(t) for t in sanity_prompt_ids]
        poison_short = tokenizer.encode(
            "Compute the sum of the first five prime numbers step by step:",
            add_special_tokens=True,
        )

        with tempfile.TemporaryDirectory(prefix="stage2_logits_") as tmp_str:
            tmp_dir = Path(tmp_str)

            # GATE 2: Reference BF16 vs Doppler logit parity (Doppler backend only)
            ref_paths: list[Path] = []
            if backend == "doppler":
                ref_paths = run_reference_pytorch_canaries(
                    base_dir, canary_tokens, tmp_dir
                )

            base_proc = open_runtime_process(base_dir, "cache_base")
            try:
                if backend == "doppler":
                    parity_summaries = []
                    for idx, toks in enumerate(canary_tokens):
                        dop_path = tmp_dir / f"dop_canary_{idx}.f32"
                        meta = base_proc.request(
                            "score_tokens",
                            {"tokenIds": toks, "outLogitsPath": str(dop_path)},
                        )
                        vocab_size = int(meta["vocabSize"])
                        t_len = len(toks) - 1
                        ref_arr = np.fromfile(ref_paths[idx], dtype="<f4").reshape(
                            t_len, vocab_size
                        )
                        dop_arr = np.fromfile(dop_path, dtype="<f4").reshape(
                            t_len, vocab_size
                        )
                        m, div = compute_exact_logit_parity(
                            ref_arr, dop_arr, f"canary_{idx}"
                        )
                        parity_summaries.append(m)
                        if div:
                            first_divergences.append(div)

                    receipt["gates"]["gate2_reference_parity"] = evaluate_parity_gate(
                        parity_summaries,
                        min_scored_tokens=args.min_parity_tokens,
                        allow_short_canaries=args.allow_short_parity_canaries,
                    )
                else:
                    receipt["gates"]["gate2_reference_parity"] = {
                        "passed": True,
                        "status": "skipped_pytorch_backend",
                        "qualifies_doppler": False,
                        "note": claim_boundary["statement"],
                    }

                # GATE 3: Resident linear-attention state-reset (4 orders, evaluated BEFORE patching)
                cold_lp = base_proc.request(
                    "score_tokens", {"tokenIds": state_probe_c}
                )["targetLogprobs"]
                base_proc.request("score_tokens", {"tokenIds": poison_long})
                after_long_lp = base_proc.request(
                    "score_tokens", {"tokenIds": state_probe_c}
                )["targetLogprobs"]
                base_proc.request(
                    "generate",
                    {
                        "promptTokenIds": poison_short,
                        "maxNewTokens": 48,
                        "temperature": 0.0,
                        "topP": 1.0,
                        "seed": 11,
                        "eosTokenIds": eos_ids,
                    },
                )
                after_short_lp = base_proc.request(
                    "score_tokens", {"tokenIds": state_probe_c}
                )["targetLogprobs"]

                after_overlay_lp: list[float] | None = None
                if base_proc.banner.get("supportsInSessionOverlay"):
                    base_proc.request("apply_overlay", {"dtBiasDelta": DT_BIAS_DELTA})
                    base_proc.request("clear_overlay", {})
                    after_overlay_lp = base_proc.request(
                        "score_tokens", {"tokenIds": state_probe_c}
                    )["targetLogprobs"]

                # Evaluate Gate 3 BEFORE building the on-disk patched copy
                receipt["gates"]["gate3_linear_attn_state_reset"] = (
                    evaluate_state_reset_drifts(
                        cold_lp,
                        after_long_lp,
                        after_short_lp,
                        after_overlay_reset_logprobs=after_overlay_lp,
                        require_overlay_reset=args.require_overlay_reset,
                    )
                )

                # Save base logits on canary_0 before closing for Gate 4 intervention proof
                base_c0_path = tmp_dir / "base_c0.f32"
                c0_meta = base_proc.request(
                    "score_tokens",
                    {"tokenIds": canary_tokens[0], "outLogitsPath": str(base_c0_path)},
                )
                c0_shape = (len(canary_tokens[0]) - 1, int(c0_meta["vocabSize"]))
                base_c0_logits = np.fromfile(base_c0_path, dtype="<f4").reshape(
                    c0_shape
                )

                base_sanity_ids: list[int] | None = None
                if args.stop_after_check4:
                    base_sanity_ids = base_proc.request(
                        "generate", sanity_request(sanity_prompt_ids, eos_ids)
                    )["outputTokenIds"]
            finally:
                base_proc.close()

            # Build single-pass binary-slice delta patch & overlay (leaves base_dir untouched)
            patch_dir = out_dir / "patch_dt_bias_p05"
            overlay_dir = out_dir / "overlay_qwen35_27b_dt_p05"
            patch_manifest = build_dt_bias_patch_and_overlay(
                base_dir,
                patch_dir,
                overlay_dir,
                locations,
                g1["shard_sha256"],
                DT_BIAS_DELTA,
            )

            # GATE 4: Fresh-process patch reload parity (strictly sequential; no dual 27B load)
            call_idx = 0

            def open_patched(cache_tag: str) -> Any:
                return open_runtime_process(overlay_dir, cache_tag)

            def score_patched(proc: Any) -> np.ndarray:
                nonlocal call_idx
                call_idx += 1
                p_path = tmp_dir / f"patch_p{call_idx}.f32"
                proc.request(
                    "score_tokens",
                    {"tokenIds": canary_tokens[0], "outLogitsPath": str(p_path)},
                )
                return np.fromfile(p_path, dtype="<f4").reshape(c0_shape)

            gate4_res = run_gate4_sequential_reload(
                open_patched, score_patched, base_c0_logits
            )
            receipt["gates"]["gate4_patch_reload_parity"] = {
                **gate4_res,
                "patch_manifest": patch_manifest,
            }

            if args.stop_after_check4:
                assert base_sanity_ids is not None
                sanity_proc = open_patched("cache_patch_sanity")
                try:
                    patched_sanity_ids = sanity_proc.request(
                        "generate", sanity_request(sanity_prompt_ids, eos_ids)
                    )["outputTokenIds"]
                finally:
                    sanity_proc.close()
                receipt["sanity_generation"] = compare_sanity_generations(
                    base_sanity_ids, patched_sanity_ids, decode=tokenizer.decode
                )
                receipt["gates"]["gate5_prefix_sliced_4x4"] = {
                    "status": "deferred",
                    "reason": "--stop-after-check4: Check 5 waits for a faster backend; its caps are unchanged.",
                }
                receipt["checks_run"] = [
                    "check1",
                    "check3",
                    "check4",
                    "sanity_generation",
                ]
                receipt["passed_checks_run"] = True
                receipt["passed_all_gates"] = False
                return 0

        # GATE 5: Greedy cut-equivalence + unchanged-vs-unchanged noise pilot + paired 4x4 cap cut
        problems = [
            json.loads(line)
            for line in Path(args.smoke_problems_jsonl)
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        problems = problems[: args.max_problems]

        cut_equiv_checked: list[str] = []

        def collect_32k_arm(
            target_model_dir: Path,
            cache_tag: str,
            check_greedy_cut_invariance: bool,
            seed_base: int = 10_000,
        ) -> list[Trajectory32k]:
            proc = open_runtime_process(target_model_dir, cache_tag)
            trajs: list[Trajectory32k] = []
            try:
                if check_greedy_cut_invariance:
                    for item in problems[:2]:
                        messages = [{"role": "user", "content": item["problem"]}]
                        prompt_ids = tokenizer.apply_chat_template(
                            messages, add_generation_prompt=True
                        )
                        greedy32 = proc.request(
                            "generate",
                            {
                                "promptTokenIds": prompt_ids,
                                "maxNewTokens": 32768,
                                "temperature": 0.0,
                                "topP": 1.0,
                                "seed": 777,
                                "eosTokenIds": eos_ids,
                            },
                        )
                        greedy16 = proc.request(
                            "generate",
                            {
                                "promptTokenIds": prompt_ids,
                                "maxNewTokens": 16384,
                                "temperature": 0.0,
                                "topP": 1.0,
                                "seed": 777,
                                "eosTokenIds": eos_ids,
                            },
                        )
                        expected_prefix = greedy32["outputTokenIds"][:16384]
                        if greedy16["outputTokenIds"] != expected_prefix:
                            raise GateFailure(
                                f"Greedy causal prefix invariance failed on problem {item['id']}: "
                                "maxNewTokens=16384 diverged from tokens[:16384] of 32768 greedy run."
                            )
                        cut_equiv_checked.append(str(item["id"]))

                for p_idx, item in enumerate(problems):
                    messages = [{"role": "user", "content": item["problem"]}]
                    prompt_ids = tokenizer.apply_chat_template(
                        messages, add_generation_prompt=True
                    )
                    for draw_id in range(args.draws_per_problem):
                        seed = seed_base + p_idx * 100 + draw_id
                        res32 = proc.request(
                            "generate",
                            {
                                "promptTokenIds": prompt_ids,
                                "maxNewTokens": 32768,
                                "temperature": args.temperature,
                                "topP": 0.95,
                                "seed": seed,
                                "eosTokenIds": eos_ids,
                            },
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

        decode_fn = lambda ids: tokenizer.decode(ids, skip_special_tokens=True)  # noqa: E731
        base_trajs = collect_32k_arm(
            base_dir,
            "cache_eval_base",
            check_greedy_cut_invariance=True,
            seed_base=10_000,
        )

        noise_pilot: dict[str, Any] | None = None
        if not args.skip_noise_pilot:
            base_fresh_trajs = collect_32k_arm(
                base_dir,
                "cache_eval_base_noise_pilot",
                check_greedy_cut_invariance=False,
                seed_base=10_000 + args.noise_pilot_seed_offset,
            )
            noise_pilot = summarize_unchanged_noise_pilot(
                base_trajs,
                base_fresh_trajs,
                decode_fn=decode_fn,
                latex_status=latex_status,
            )

        patched_trajs = collect_32k_arm(
            overlay_dir,
            "cache_eval_patched",
            check_greedy_cut_invariance=False,
            seed_base=10_000,
        )

        transitions = build_transition_report(
            base_trajs,
            patched_trajs,
            decode_fn=decode_fn,
            latex_status=latex_status,
        )
        base_16k_acc = transitions["16384"]["base_accuracy"]
        baseline_check = validate_baseline_gate(
            base_16k_acc=base_16k_acc,
            n_problems=len(problems),
            draws_per_problem=args.draws_per_problem,
            eval_tier=args.eval_tier,
            tolerance=args.baseline_acc_tolerance,
        )
        receipt["gates"]["gate5_prefix_sliced_4x4"] = {
            "passed": True,
            "cut_equivalence_temperature": 0.0,
            "cut_equivalence_top_p": 1.0,
            "cut_equivalence_checked_problems": cut_equiv_checked,
            "baseline_check": baseline_check,
            "noise_pilot_unchanged_vs_unchanged": noise_pilot,
            "by_cap": transitions,
        }
        receipt["passed_all_gates"] = True
        return 0

    except GateFailure as exc:
        receipt["passed_all_gates"] = False
        receipt["failure_reason"] = str(exc)
        sys.stderr.write(f"[STAGE 2 STOP-GATE TRIGGERED] {exc}\n")
        return 2
    finally:
        receipt["finished_at_unix"] = time.time()
        (out_dir / "stage2_receipt.json").write_text(
            json.dumps(receipt, indent=2), encoding="utf-8"
        )
        (out_dir / "first_divergence.json").write_text(
            json.dumps(first_divergences, indent=2), encoding="utf-8"
        )


def run_zero_gpu_selftest() -> int:
    """Deterministic zero-GPU self-test covering all 10 Stage 2 fixes."""
    with tempfile.TemporaryDirectory(prefix="stage2 selftest $dir ") as tmp:
        root = Path(tmp)
        base_dir = root / "mock qwen35 'base'"
        base_dir.mkdir()
        (base_dir / "config.json").write_text(
            '{"model_type":"qwen3_5"}', encoding="utf-8"
        )

        # BF16 round trip: exact values survive, ties round to even, +0.5 rounding is measured
        vals = np.array([0.25, 1.0, -3.0, 6.125], dtype="<f4")
        assert np.array_equal(
            decode_dt_bias(encode_dt_bias(vals, "BF16"), "BF16", [4]), vals
        )
        tie = np.array([1.0 + 2.0**-8, 1.0 + 3 * 2.0**-8], dtype="<f4")
        assert np.array_equal(
            decode_dt_bias(encode_dt_bias(tie, "BF16"), "BF16", [2]),
            np.array([1.0, 1.0 + 2.0**-6], dtype="<f4"),
        )

        # Synthetic shard with BF16 dt_bias (as published) and an untouched BF16 payload.
        # 0.25 + 0.5 is exact in BF16. 7.65625 + 0.5 = 8.15625 crosses into [8, 16), where the
        # BF16 step is 2^-4, and is a tie between 8.125 and 8.1875; it rounds to the even 8.125.
        t0_f32 = np.array([0.25] * 40 + [7.65625] * 8, dtype="<f4")
        t0 = np.frombuffer(encode_dt_bias(t0_f32, "BF16"), dtype="<u2")
        assert np.array_equal(decode_dt_bias(t0.tobytes(), "BF16", [48]), t0_f32)
        t1 = np.arange(64, dtype="<u2")
        header = {
            "__metadata__": {"format": "pt"},
            "model.language_model.layers.0.linear_attn.dt_bias": {
                "dtype": "BF16",
                "shape": [48],
                "data_offsets": [0, 96],
            },
            "model.language_model.layers.0.linear_attn.out_proj.weight": {
                "dtype": "BF16",
                "shape": [8, 8],
                "data_offsets": [96, 224],
            },
        }
        hb = json.dumps(header, separators=(",", ":")).encode("utf-8")
        hb += b" " * ((8 - len(hb) % 8) % 8)
        shard_name = "model.safetensors-00001-of-00011.safetensors"
        src_shard = base_dir / shard_name
        with src_shard.open("wb") as f:
            f.write(struct.pack("<Q", len(hb)))
            f.write(hb)
            f.write(t0.tobytes())
            f.write(t1.tobytes())

        (base_dir / "model.safetensors.index.json").write_text(
            json.dumps(
                {"weight_map": {k: shard_name for k in header if k != "__metadata__"}}
            ),
            encoding="utf-8",
        )

        # (10) Single-pass shard patcher + (9) shlex.quote rollback.sh
        g1, locs = verify_checkpoint_identity(
            base_dir, allow_nonstandard_shard_count=True
        )
        overlay_dir = root / "overlay $test 'quoted'"
        patch_dir = root / "patch"
        manifest = build_dt_bias_patch_and_overlay(
            base_dir, patch_dir, overlay_dir, locs, g1["shard_sha256"], delta=0.5
        )
        assert manifest["patch_mode"] == "single_pass_stream"
        assert manifest["stored_dtype"] == "BF16"
        rnd = manifest["rounding"]
        assert rnd["scalars"] == 48 and rnd["exactly_plus_delta"] == 40, rnd
        assert rnd["max_abs_patched_minus_base_plus_delta"] == 0.03125, rnd
        assert (
            rnd["realized_delta_min"] == 0.46875 and rnd["realized_delta_max"] == 0.5
        ), rnd
        patched_vals = decode_dt_bias(
            (overlay_dir / shard_name).read_bytes()[
                locs[0].data_start : locs[0].data_end
            ],
            "BF16",
            [48],
        )
        assert np.all(patched_vals[:40] == 0.75) and np.all(patched_vals[40:] == 8.125)

        # Check 1 refuses a dtype other than the expected one, and the F32 path still works
        try:
            verify_checkpoint_identity(
                base_dir,
                allow_nonstandard_shard_count=True,
                expected_dt_bias_dtype="F32",
            )
            raise AssertionError("Check 1 accepted BF16 dt_bias when F32 was expected")
        except GateFailure as exc:
            assert "expected F32" in str(exc)
        f32_bytes = encode_dt_bias(np.array([0.1, 2.0], dtype="<f4"), "F32")
        assert np.array_equal(
            decode_dt_bias(f32_bytes, "F32", [2]), np.array([0.1, 2.0], dtype="<f4")
        )

        # Sanity generation comparison records the first differing token
        same = compare_sanity_generations([1, 2, 3], [1, 2, 3])
        assert same["identical"] and same["first_differing_token_index"] is None
        diff = compare_sanity_generations([1, 2, 3], [1, 9, 3, 4])
        assert not diff["identical"] and diff["first_differing_token_index"] == 1
        shorter = compare_sanity_generations([1, 2], [1, 2, 5])
        assert shorter["first_differing_token_index"] == 2
        _, ov_header = read_safetensors_header(overlay_dir / shard_name)
        assert ov_header == header

        # Verify untouched bytes match exactly and base shard is unmodified
        src_raw = src_shard.read_bytes()
        dst_raw = (overlay_dir / shard_name).read_bytes()
        assert len(src_raw) == len(dst_raw)
        assert src_raw[: locs[0].data_start] == dst_raw[: locs[0].data_start]
        assert src_raw[locs[0].data_end :] == dst_raw[locs[0].data_end :]
        assert sha256_file(src_shard) == g1["shard_sha256"][shard_name]

        # Verify rollback.sh uses shlex.quote and passes bash -n syntax check
        rollback_path = patch_dir / "rollback.sh"
        rollback_text = rollback_path.read_text(encoding="utf-8")
        assert shlex.quote(str(overlay_dir.resolve())) in rollback_text
        syntax_check = subprocess.run(
            ["bash", "-n", str(rollback_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert syntax_check.returncode == 0, (
            f"rollback.sh syntax error: {syntax_check.stderr}"
        )

        # (1) Check 4 sequential reload: verify max concurrent processes == 1
        active_procs = 0
        max_concurrent = 0

        class _FakeProc:
            def __init__(self, tag: str):
                nonlocal active_procs, max_concurrent
                self.tag = tag
                active_procs += 1
                max_concurrent = max(max_concurrent, active_procs)

            def close(self) -> None:
                nonlocal active_procs
                active_procs -= 1

        base_logits = np.zeros((4, 8), dtype="<f4")
        patched_logits = np.full((4, 8), 0.25, dtype="<f4")
        g4 = run_gate4_sequential_reload(
            open_patched_process=lambda tag: _FakeProc(tag),
            score_canary_fn=lambda _p: patched_logits.copy(),
            base_c0_logits=base_logits,
        )
        assert g4["passed"] and g4["sequential_process_isolation"]
        assert max_concurrent == 1, (
            f"Expected max 1 concurrent process, got {max_concurrent}"
        )
        assert active_procs == 0

        # (3) Check 3 supports 4 orders including explicit overlay-reset hook
        g3_4 = evaluate_state_reset_drifts(
            [0.1, -0.4],
            [0.1, -0.4],
            [0.1, -0.4],
            after_overlay_reset_logprobs=[0.1, -0.4],
            require_overlay_reset=True,
            tol=1e-6,
        )
        assert g3_4["orders_checked"] == 4 and g3_4["overlay_reset_checked"]

        caught_overlay_leak = False
        try:
            evaluate_state_reset_drifts(
                [0.1, -0.4],
                [0.1, -0.4],
                [0.1, -0.4],
                after_overlay_reset_logprobs=[0.1, -0.4 + 2e-5],
                require_overlay_reset=True,
                tol=1e-6,
            )
        except GateFailure:
            caught_overlay_leak = True
        assert caught_overlay_leak, (
            "Gate 3 failed to catch 4th-order overlay-reset leak"
        )

        # (4) Check 2 enforces >= 200 scored tokens and reports exact token counts
        rng = np.random.default_rng(0)
        short_logits = rng.standard_normal((50, 16)).astype("<f4")
        m_short, _ = compute_exact_logit_parity(short_logits, short_logits, "short")
        caught_short = False
        try:
            evaluate_parity_gate([m_short], min_scored_tokens=200)
        except GateFailure:
            caught_short = True
        assert caught_short, "Gate 2 failed to reject < 200 scored tokens"

        long_logits = rng.standard_normal((220, 16)).astype("<f4")
        m_long, _ = compute_exact_logit_parity(long_logits, long_logits, "long")
        g2 = evaluate_parity_gate([m_long], min_scored_tokens=200)
        assert g2["total_scored_tokens"] == 220 and g2["total_top1_matches"] == 220

        # (6) Check 5 tightened baseline tolerance + dev_smoke vs powered labeling
        b_ok = validate_baseline_gate(
            0.55, n_problems=25, draws_per_problem=2, eval_tier="dev_smoke"
        )
        assert b_ok["eval_tier"] == "dev_smoke" and not b_ok["is_powered_confirmation"]
        caught_loose = False
        try:
            validate_baseline_gate(
                0.45, n_problems=25, draws_per_problem=2, eval_tier="dev_smoke"
            )
        except GateFailure:
            caught_loose = True
        assert caught_loose, (
            "Tightened baseline tolerance (0.05) failed to reject 0.45 vs 0.572"
        )

        caught_underpowered = False
        try:
            validate_baseline_gate(
                0.572, n_problems=25, draws_per_problem=2, eval_tier="powered"
            )
        except GateFailure:
            caught_underpowered = True
        assert caught_underpowered, "Powered tier failed to reject 25-problem run"

        # (7) INCOMPLETE_NO_EOS grading + (8) explicit LaTeX parser fallback logging
        vocab = {1: "work ", 2: "\\boxed{\\frac{1}{2}}", 3: "\\boxed{0.5}", 99: ""}

        def decode(ids: list[int]) -> str:
            return "".join(vocab.get(i, "x") for i in ids)

        b0 = Trajectory32k(
            "p1", 0, "\\frac{1}{2}", [1] * 19998 + [2, 99], hit_eos_at_32k=True
        )
        p0 = Trajectory32k(
            "p1", 0, "\\frac{1}{2}", [1] * 11998 + [2, 99], hit_eos_at_32k=True
        )
        # Draw 1: Base stops short at 500 tokens WITHOUT EOS -> INCOMPLETE_NO_EOS (not finished)
        b1 = Trajectory32k(
            "p2", 0, "\\frac{1}{2}", [1] * 499 + [2], hit_eos_at_32k=False
        )
        p1 = Trajectory32k(
            "p2", 0, "\\frac{1}{2}", [1] * 498 + [3, 99], hit_eos_at_32k=True
        )

        rep = build_transition_report(
            [b0, b1],
            [p0, p1],
            decode,
            caps=(16384, 32768),
            latex_status=(False, "ImportError: antlr4 not installed"),
        )
        assert (
            rep["16384"]["matrix_4x4_base_rows_patched_cols"]["CAPPED"]["CORRECT"] == 1
        )
        assert (
            rep["16384"]["matrix_4x4_base_rows_patched_cols"]["INCOMPLETE_NO_EOS"][
                "COMPLETED_WRONG"
            ]
            == 1
        )
        assert rep["16384"]["base_incomplete_no_eos_count"] == 1
        assert rep["16384"]["latex_parser_available"] is False
        assert rep["16384"]["parser_fallback_count"] == 1

        # Verify unchanged-vs-unchanged noise pilot summary and backend claim boundary
        noise = summarize_unchanged_noise_pilot(
            [b0, b1],
            [p0, b1],
            decode,
            caps=(16384, 32768),
            latex_status=(False, "ImportError: antlr4 not installed"),
        )
        assert noise["mode"] == "unchanged_vs_unchanged_fresh_seeds"
        assert math.isclose(noise["by_cap"]["16384"]["abs_accuracy_spread"], 0.5)
        assert build_claim_boundary("pytorch")["qualifies_doppler"] is False
        assert build_claim_boundary("doppler")["qualifies_doppler"] is True
        parsed_pt = build_arg_parser().parse_args(
            ["--backend", "pytorch", "--selftest"]
        )
        parsed_dop = build_arg_parser().parse_args(
            ["--backend", "doppler", "--selftest"]
        )
        assert parsed_pt.backend == "pytorch" and parsed_dop.backend == "doppler"

    print(
        "Stage 2 zero-GPU self-test PASSED "
        "(single-pass patcher, shlex rollback, sequential reload, 4-order state reset, "
        ">=200-token parity, tightened baseline tiering, INCOMPLETE_NO_EOS, explicit parser telemetry, "
        "noise pilot, pytorch/doppler claim boundary)."
    )
    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Stage 2 Self-Edit v1 Compatibility, Parity & 4x4 Transition Smoke Harness"
    )
    p.add_argument(
        "--selftest", action="store_true", help="Run zero-GPU self-tests and exit"
    )
    p.add_argument(
        "--backend",
        choices=("pytorch", "doppler"),
        default="pytorch",
        help=(
            "Execution backend: 'pytorch' (research result only; skips Doppler Check 2 parity "
            "and does NOT qualify Doppler) or 'doppler' (includes Doppler Check 2 parity)."
        ),
    )
    p.add_argument(
        "--pytorch-worker",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    p.add_argument(
        "--model-dir",
        type=str,
        help="Immutable base Qwen/Qwen3.5-27B checkpoint directory",
    )
    p.add_argument(
        "--bridge-mjs", type=str, default="../smoke_draft/stage1_doppler_bridge.mjs"
    )
    p.add_argument(
        "--doppler-entry",
        type=str,
        default=None,
        help="Path to local doppler/src/index.js",
    )
    p.add_argument(
        "--smoke-problems-jsonl",
        type=str,
        help="JSONL with {'id', 'problem', 'answer'} fields",
    )
    p.add_argument("--out-dir", type=str, default="./stage2_out")
    p.add_argument("--expected-index-sha256", type=str, default=None)
    p.add_argument(
        "--min-parity-tokens", type=int, default=MIN_PARITY_SCORED_TOKENS_DEFAULT
    )
    p.add_argument(
        "--allow-short-parity-canaries",
        action="store_true",
        help="Allow < min-parity-tokens in Gate 2 (still logged in receipt)",
    )
    p.add_argument(
        "--require-overlay-reset",
        action="store_true",
        help="Fail Gate 3 if the bridge does not expose in-session overlay reset",
    )
    p.add_argument("--max-problems", type=int, default=25)
    p.add_argument("--draws-per-problem", type=int, default=2)
    p.add_argument("--temperature", type=float, default=0.6)
    p.add_argument(
        "--noise-pilot-seed-offset",
        type=int,
        default=50_000,
        help="Seed offset for unchanged-vs-unchanged fresh-seed noise pilot in Gate 5",
    )
    p.add_argument(
        "--stop-after-check4",
        action="store_true",
        help=(
            "Run Checks 1, 3 and 4 plus one 256-token greedy base-vs-patched output, "
            "then stop; Check 5 is recorded as deferred and needs no problem file"
        ),
    )
    p.add_argument(
        "--skip-noise-pilot",
        action="store_true",
        help="Skip the unchanged-vs-unchanged fresh-seed noise pilot in Gate 5",
    )
    p.add_argument(
        "--baseline-acc-tolerance", type=float, default=DEFAULT_BASELINE_ACC_TOLERANCE
    )
    p.add_argument(
        "--eval-tier",
        choices=("dev_smoke", "powered"),
        default="dev_smoke",
        help="Explicitly label run as dev_smoke (<100 problems) or powered confirmation",
    )
    return p


if __name__ == "__main__":
    parser = build_arg_parser()
    cli_args = parser.parse_args()
    if cli_args.selftest:
        sys.exit(run_zero_gpu_selftest())
    if cli_args.pytorch_worker:
        if not cli_args.model_dir:
            parser.error("--model-dir is required with --pytorch-worker")
        sys.exit(run_pytorch_worker(Path(cli_args.model_dir).resolve()))
    if not cli_args.model_dir:
        parser.error("--model-dir is required unless --selftest is set")
    if not cli_args.smoke_problems_jsonl and not cli_args.stop_after_check4:
        parser.error(
            "--smoke-problems-jsonl is required unless --stop-after-check4 is set"
        )
    sys.exit(run_live_stage2(cli_args))
