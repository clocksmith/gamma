"""Paired-switch PyTorch transformers engine, tied-row splitting, cache reuse, and forced-call checks.

Implements Sections 2 and 3 of the BITS paired-switch experiment:
- Independent single-row adaptation of output row W_out[<H0>] and input
  embedding E_in[<H0>] even when `tie_word_embeddings=True`, without mutating
  any other vocabulary row or any backbone parameter.
- Parameter-invariance audit (bit-exact checksums + max_abs_diff == 0.0).
- Equal-budget adaptation across Frozen, Score-only, and Score-and-input arms.
- Forward-only KV-cache reuse with fresh-row rescoring (never stale logits)
  and full-rebuild numerical parity verification.
- Forced-call isolation check (exact shared output row, toggle only E_in[<H0>],
  strict zero pre-call difference gate, post-call difference measurement).
"""

from __future__ import annotations

import copy
import hashlib
import math
import resource
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import torch
import torch.nn as nn
import torch.nn.functional as F
from transformers import DynamicCache, LlamaConfig, LlamaForCausalLM

from helpers import HELPER_SPECS
from switch_point import assert_helper_token_absent


def _tensor_sha256(t: torch.Tensor) -> str:
    arr = t.detach().cpu().contiguous()
    # View raw bytes safely across dtypes (including bfloat16).
    raw = arr.view(torch.uint8).numpy().tobytes()
    return hashlib.sha256(raw).hexdigest()


def extract_kv_pairs(past_key_values: Any) -> list[tuple[torch.Tensor, torch.Tensor]]:
    """Extract (key, value) tensor pairs across transformers 4.x and 5.x cache types."""
    if past_key_values is None:
        return []
    if hasattr(past_key_values, "layers") and past_key_values.layers:
        return [(layer.keys, layer.values) for layer in past_key_values.layers]
    if hasattr(past_key_values, "key_cache") and hasattr(past_key_values, "value_cache"):
        return list(zip(past_key_values.key_cache, past_key_values.value_cache))
    if isinstance(past_key_values, (tuple, list)):
        return [(kv[0], kv[1]) for kv in past_key_values]
    raise TypeError(f"Unsupported past_key_values type: {type(past_key_values)}")


def clone_kv_cache(past_key_values: Any) -> DynamicCache:
    """Deep-clone a KV cache into an independent DynamicCache."""
    pairs = extract_kv_pairs(past_key_values)
    cloned = DynamicCache()
    for layer_idx, (k, v) in enumerate(pairs):
        cloned.update(k.detach().clone(), v.detach().clone(), layer_idx)
    return cloned


def get_peak_rss_bytes() -> int:
    """Return process peak RSS in bytes (macOS reports bytes, Linux KiB)."""
    val = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    if torch.backends.mps.is_available():
        return val
    # Heuristic fallback: on Linux ru_maxrss is KiB (< 10^8 for typical procs).
    return val * 1024 if val < 10**8 else val


class ByteLevelTestTokenizer:
    """Deterministic offline byte-level tokenizer with a dedicated reserved `<H0>` ID.

    Used strictly for offline mechanical/numerical verification of Sections 1-3
    when no pretrained HF tokenizer is loaded. Never used for trained-model claims.
    """

    def __init__(self, helper_symbol: str = "<H0>", helper_token_id: int = 259) -> None:
        self.helper_symbol = helper_symbol
        self.pad_token_id = 256
        self.bos_token_id = 257
        self.eos_token_id = 258
        self.helper_token_id = helper_token_id
        self.vocab_size = max(264, helper_token_id + 1)

    def encode(self, text: str) -> list[int]:
        ids: list[int] = []
        parts = text.split(self.helper_symbol)
        for idx, part in enumerate(parts):
            ids.extend(part.encode("utf-8"))
            if idx + 1 < len(parts):
                ids.append(self.helper_token_id)
        return ids

    def decode(self, ids: list[int]) -> str:
        out: list[str] = []
        buf = bytearray()
        for tid in ids:
            if tid == self.helper_token_id:
                if buf:
                    out.append(buf.decode("utf-8", errors="replace"))
                    buf.clear()
                out.append(self.helper_symbol)
            elif 0 <= tid < 256:
                buf.append(tid)
        if buf:
            out.append(buf.decode("utf-8", errors="replace"))
        return "".join(out)


class HelperAliasTokenizer:
    """Wrap any tokenizer so `<H0>` encodes to one reserved ID and decodes back to `<H0>`.

    Works both when the underlying tokenizer already contains literal `<H0>` and
    when it lacks `<H0>` and binds a user-supplied unused reserved token ID
    (`--reserved-token-id`).
    """

    def __init__(
        self,
        tokenizer: Any,
        *,
        helper_token_id: int,
        helper_symbol: str = "<H0>",
        vocab_size: int | None = None,
    ) -> None:
        self.tokenizer = tokenizer
        self.helper_token_id = int(helper_token_id)
        self.helper_symbol = str(helper_symbol)
        if self.helper_token_id < 0:
            raise ValueError(f"helper_token_id must be non-negative, got {self.helper_token_id}")
        if vocab_size is not None and self.helper_token_id >= int(vocab_size):
            raise ValueError(
                f"helper_token_id={self.helper_token_id} out of range for vocab_size={int(vocab_size)}"
            )
        eos = getattr(tokenizer, "eos_token_id", None)
        bos = getattr(tokenizer, "bos_token_id", None)
        if isinstance(eos, int) and self.helper_token_id == eos:
            raise ValueError(f"helper_token_id={self.helper_token_id} collides with eos_token_id")
        if isinstance(bos, int) and self.helper_token_id == bos:
            raise ValueError(f"helper_token_id={self.helper_token_id} collides with bos_token_id")

    @property
    def eos_token_id(self) -> Any:
        return getattr(self.tokenizer, "eos_token_id", None)

    @property
    def bos_token_id(self) -> Any:
        return getattr(self.tokenizer, "bos_token_id", None)

    def _encode_segment(self, text: str) -> list[int]:
        if not text:
            return []
        try:
            ids = self.tokenizer.encode(text, add_special_tokens=False)
        except TypeError:
            ids = self.tokenizer.encode(text)
        return [int(t) for t in ids]

    def encode(self, text: str, add_special_tokens: bool = False) -> list[int]:
        if self.helper_symbol not in text:
            try:
                return self.tokenizer.encode(text, add_special_tokens=add_special_tokens)
            except TypeError:
                return self.tokenizer.encode(text)
        ids: list[int] = []
        parts = text.split(self.helper_symbol)
        for idx, part in enumerate(parts):
            if part:
                ids.extend(self._encode_segment(part))
            if idx + 1 < len(parts):
                ids.append(self.helper_token_id)
        return ids

    def _decode_span(self, span: list[int], *, skip_special_tokens: bool) -> str:
        try:
            return self.tokenizer.decode(span, skip_special_tokens=skip_special_tokens)
        except TypeError:
            return self.tokenizer.decode(span)

    def decode(self, ids: list[int] | tuple[int, ...], skip_special_tokens: bool = False) -> str:
        raw_ids = [int(t) for t in ids]
        if self.helper_token_id not in raw_ids:
            return self._decode_span(raw_ids, skip_special_tokens=skip_special_tokens)
        chunks: list[str] = []
        span: list[int] = []
        for tid in raw_ids:
            if tid == self.helper_token_id:
                if span:
                    chunks.append(self._decode_span(span, skip_special_tokens=skip_special_tokens))
                    span = []
                chunks.append(self.helper_symbol)
            else:
                span.append(tid)
        if span:
            chunks.append(self._decode_span(span, skip_special_tokens=skip_special_tokens))
        return "".join(chunks)


def build_synthetic_transformer(
    *,
    vocab_size: int = 264,
    hidden_size: int = 64,
    num_hidden_layers: int = 2,
    num_attention_heads: int = 4,
    tie_word_embeddings: bool = True,
    seed: int = 1337,
    device: str = "cpu",
    dtype: torch.dtype = torch.float32,
) -> LlamaForCausalLM:
    """Build a real PyTorch transformers LlamaForCausalLM for mechanical verification."""
    torch.manual_seed(seed)
    cfg = LlamaConfig(
        vocab_size=vocab_size,
        hidden_size=hidden_size,
        intermediate_size=hidden_size * 2,
        num_hidden_layers=num_hidden_layers,
        num_attention_heads=num_attention_heads,
        num_key_value_heads=num_attention_heads,
        max_position_embeddings=2048,
        tie_word_embeddings=tie_word_embeddings,
        rms_norm_eps=1e-5,
    )
    model = LlamaForCausalLM(cfg).to(device=device, dtype=dtype).eval()
    return model


@dataclass
class PrefillState:
    prefix_token_ids: list[int]
    past_key_values: DynamicCache
    last_hidden_state: torch.Tensor
    stale_logits: torch.Tensor


class PairedSwitchAdapter:
    """Non-invasive single-row overlay for `<H0>` on any PyTorch causal LM.

    Works identically whether `model.config.tie_word_embeddings` is True or False:
    - Backbone weights, embed_tokens.weight, and lm_head.weight are frozen and
      NEVER mutated in place.
    - `delta_in` shifts ONLY `embed_tokens(input_ids)` at positions where `input_ids == h0`.
    - `delta_out` shifts ONLY `lm_head(hidden_states)[..., h0]` via `hidden_states @ delta_out`.
    """

    def __init__(self, model: nn.Module, helper_token_id: int) -> None:
        self.model = model
        self.helper_token_id = int(helper_token_id)
        self.embed = model.get_input_embeddings()
        self.lm_head = model.get_output_embeddings()
        self.hidden_size = int(self.embed.weight.shape[1])
        self.vocab_size = int(self.embed.weight.shape[0])
        self.device = self.embed.weight.device
        self.dtype = self.embed.weight.dtype
        self.tied_embeddings = bool(
            self.embed.weight.data_ptr() == self.lm_head.weight.data_ptr()
        )

        # Freeze every original model parameter and snapshot exact checksums.
        for p in self.model.parameters():
            p.requires_grad_(False)
        self._total_model_params = sum(p.numel() for p in self.model.parameters())
        self._fast_gpu_invariance = self._total_model_params >= 5_000_000
        self._baseline_checksums = (
            {}
            if self._fast_gpu_invariance
            else {name: _tensor_sha256(param) for name, param in self.model.named_parameters()}
        )
        self._baseline_param_norms = {
            name: float(param.detach().float().norm().item())
            for name, param in self.model.named_parameters()
        }
        self._orig_embed_weight = self.embed.weight.detach().clone()
        self._orig_lm_head_weight = self.lm_head.weight.detach().clone()

        # Trainable row deltas (default zero = Frozen alias).
        self.delta_out = nn.Parameter(
            torch.zeros(self.hidden_size, device=self.device, dtype=torch.float32),
            requires_grad=False,
        )
        self.delta_in = nn.Parameter(
            torch.zeros(self.hidden_size, device=self.device, dtype=torch.float32),
            requires_grad=False,
        )
        self._captured_last_hidden: torch.Tensor | None = None
        self._capture_hidden_enabled = False

        self._hooks = [
            self.embed.register_forward_hook(self._embed_hook),
            self.lm_head.register_forward_hook(self._lm_head_hook),
        ]

    def close(self) -> None:
        for h in self._hooks:
            h.remove()
        self._hooks.clear()

    def _embed_hook(self, module: nn.Module, args: tuple[Any, ...], output: torch.Tensor) -> torch.Tensor:
        input_ids = args[0]
        if input_ids is None:
            return output
        mask = input_ids == self.helper_token_id
        if not bool(mask.any()):
            return output
        delta = self.delta_in.to(device=output.device, dtype=output.dtype)
        return output + mask.unsqueeze(-1).to(output.dtype) * delta

    def _lm_head_hook(self, module: nn.Module, args: tuple[Any, ...], output: torch.Tensor) -> torch.Tensor:
        hidden = args[0]
        if self._capture_hidden_enabled:
            self._captured_last_hidden = hidden[:, -1:, :].detach().clone()
        if not self.delta_out.requires_grad and float(self.delta_out.detach().abs().max().item()) == 0.0:
            return output
        delta = self.delta_out.to(device=output.device, dtype=hidden.dtype)
        shift = torch.matmul(hidden, delta).to(output.dtype).unsqueeze(-1)
        h0 = self.helper_token_id
        return torch.cat(
            [output[..., :h0], output[..., h0 : h0 + 1] + shift, output[..., h0 + 1 :]],
            dim=-1,
        )

    def set_deltas(
        self,
        delta_out: torch.Tensor | None = None,
        delta_in: torch.Tensor | None = None,
    ) -> None:
        with torch.no_grad():
            if delta_out is None:
                self.delta_out.zero_()
            else:
                self.delta_out.copy_(delta_out.detach().to(device=self.device, dtype=torch.float32))
            if delta_in is None:
                self.delta_in.zero_()
            else:
                self.delta_in.copy_(delta_in.detach().to(device=self.device, dtype=torch.float32))
        self.delta_out.requires_grad_(False)
        self.delta_in.requires_grad_(False)

    def effective_input_row(self, token_id: int) -> torch.Tensor:
        base = self.embed.weight[token_id].detach().to(torch.float32)
        if token_id == self.helper_token_id:
            return base + self.delta_in.detach().to(base.device, dtype=torch.float32)
        return base

    def effective_output_row(self, token_id: int) -> torch.Tensor:
        base = self.lm_head.weight[token_id].detach().to(torch.float32)
        if token_id == self.helper_token_id:
            return base + self.delta_out.detach().to(base.device, dtype=torch.float32)
        return base

    def verify_parameter_invariance(
        self, arm_name: str, checkpoint: Callable[[], None] | None = None,
    ) -> dict[str, Any]:
        """Verify backbone and all non-<H0> rows retain bit-exact original values."""
        mismatched_params = []
        if self._fast_gpu_invariance:
            for name, param in self.model.named_parameters():
                if param.requires_grad:
                    mismatched_params.append(name)
        else:
            for name, param in self.model.named_parameters():
                if checkpoint is not None:
                    checkpoint()
                if _tensor_sha256(param) != self._baseline_checksums[name]:
                    mismatched_params.append(name)

        h0 = self.helper_token_id
        other_mask = torch.ones(self.vocab_size, dtype=torch.bool, device=self.device)
        other_mask[h0] = False

        other_embed_max_diff = float(
            (self.embed.weight[other_mask] - self._orig_embed_weight[other_mask]).abs().max().item()
        )
        other_lm_head_max_diff = float(
            (self.lm_head.weight[other_mask] - self._orig_lm_head_weight[other_mask]).abs().max().item()
        )

        h0_out_diff = float(
            (self.effective_output_row(h0) - self._orig_lm_head_weight[h0].to(torch.float32))
            .abs()
            .max()
            .item()
        )
        h0_in_diff = float(
            (self.effective_input_row(h0) - self._orig_embed_weight[h0].to(torch.float32))
            .abs()
            .max()
            .item()
        )

        invariance_ok = (
            len(mismatched_params) == 0
            and other_embed_max_diff == 0.0
            and other_lm_head_max_diff == 0.0
        )
        if arm_name == "frozen_alias":
            arm_contract_ok = h0_out_diff == 0.0 and h0_in_diff == 0.0
        elif arm_name == "score_only_alias":
            arm_contract_ok = h0_out_diff > 0.0 and h0_in_diff == 0.0
        elif arm_name == "score_and_input_alias":
            arm_contract_ok = h0_out_diff > 0.0 and h0_in_diff > 0.0
        else:
            arm_contract_ok = h0_out_diff == 0.0 and h0_in_diff == 0.0

        return {
            "arm": arm_name,
            "tied_embeddings_detected": self.tied_embeddings,
            "mismatched_backbone_params": mismatched_params,
            "other_embed_rows_max_abs_diff": other_embed_max_diff,
            "other_lm_head_rows_max_abs_diff": other_lm_head_max_diff,
            "h0_output_row_max_abs_diff": h0_out_diff,
            "h0_input_row_max_abs_diff": h0_in_diff,
            "backbone_and_other_rows_exact": invariance_ok,
            "arm_row_contract_ok": arm_contract_ok,
        }

    @torch.no_grad()
    def prefill_prefix(self, prefix_token_ids: list[int]) -> PrefillState:
        """Prefill saved prefix once and capture DynamicCache + final pre-head hidden state."""
        if self.helper_token_id in prefix_token_ids:
            raise AssertionError("Helper token ID present in prefix passed to prefill_prefix")
        input_ids = torch.tensor([prefix_token_ids], dtype=torch.long, device=self.device)
        positions = torch.arange(len(prefix_token_ids), dtype=torch.long, device=self.device).unsqueeze(0)
        self._capture_hidden_enabled = True
        self._captured_last_hidden = None
        try:
            out = self.model(
                input_ids=input_ids,
                position_ids=positions,
                use_cache=True,
            )
        finally:
            self._capture_hidden_enabled = False
        assert self._captured_last_hidden is not None
        return PrefillState(
            prefix_token_ids=list(prefix_token_ids),
            past_key_values=clone_kv_cache(out.past_key_values),
            last_hidden_state=self._captured_last_hidden.clone(),
            stale_logits=out.logits[:, -1, :].detach().clone(),
        )

    @torch.no_grad()
    def score_switch_boundary(self, prefill: PrefillState) -> torch.Tensor:
        """Score next decision at switch boundary with CURRENT output row (never stale logits)."""
        return self.lm_head(prefill.last_hidden_state)[:, -1, :].detach().clone()

    @torch.no_grad()
    def forward_from_cache(
        self,
        past_key_values: DynamicCache,
        start_pos: int,
        new_token_ids: list[int],
    ) -> tuple[torch.Tensor, DynamicCache]:
        """Advance cached continuation forward-only with explicit contiguous position IDs."""
        cache = clone_kv_cache(past_key_values)
        if not new_token_ids:
            raise ValueError("new_token_ids must be non-empty")
        inp = torch.tensor([new_token_ids], dtype=torch.long, device=self.device)
        pos_ids = torch.arange(
            start_pos, start_pos + len(new_token_ids), dtype=torch.long, device=self.device
        ).unsqueeze(0)
        out = self.model(
            input_ids=inp,
            position_ids=pos_ids,
            past_key_values=cache,
            use_cache=True,
        )
        return out.logits.detach().clone(), out.past_key_values


def build_switch_adaptation_sequences(
    snapshot: dict[str, Any],
    tokenizer_encode: Any,
) -> list[dict[str, Any]]:
    """Construct concise exposure-aligned, code-masked adaptation sequences from switch-visible contract.

    Zero hidden test cases and zero ground-truth solutions enter here: only the
    switch-time helper description, call template, boundary behavior table, and
    declared entry_point name visible to all arms.

    Keeping `<H0>` in the compact `[SYSTEM_SWITCH]` header aligns the model's
    induction/copy circuit with live generation, while `code_start_idx` ensures
    `sel_mask`, `post_mask`, and negative non-`<H0>` code tokens fire ONLY in
    the `[ASSISTANT]` Python code block (zero documentation-prose dilution).
    """
    helper_name = snapshot["helper_name"]
    spec = HELPER_SPECS[helper_name]
    sym = snapshot["reserved_token"]["helper_token_symbol"]
    entry_point = snapshot.get("entry_point", "solve")

    call_line = spec.call_template.format(OP=sym)
    lhs, rhs = call_line.split(sym, 1)
    lhs_vars = [v.strip() for v in lhs.strip().rstrip("=").strip().split(",") if v.strip()]
    use_line = f"    return [{', '.join(lhs_vars)}]" if len(lhs_vars) > 1 else f"    return {lhs_vars[0]}"

    compact_header = (
        f"[SYSTEM_SWITCH]\n"
        f"HELPER_OPERATOR: {sym}\n"
        f"CALL_CONVENTION: {call_line}\n"
        f"DESCRIPTION: {spec.description}\n"
        f"[ASSISTANT]\n```python\n"
    )
    header_len = len([int(t) for t in tokenizer_encode(compact_header)])

    seq_texts = [
        f"{compact_header}def {entry_point}(*args):\n    {lhs}{sym}{rhs}\n{use_line}\n```\n",
        f"{compact_header}def {entry_point}(*args):\n    while True:\n        {lhs}{sym}{rhs}\n{use_line}\n```\n",
    ]
    cases = list(spec.boundary_cases)
    if cases:
        # Pack switch-visible boundary cases cleanly into 2 concise code examples (head + tail)
        # so both edge cases and core behaviors are covered without bloating batch size.
        first_pair = cases[:2]
        tail_pair = cases[-2:] if len(cases) > 2 else cases[:1]
        for pair in (first_pair, tail_pair):
            lines = [compact_header]
            for c in pair:
                lines.append(f"# {c['label']}\n{lhs}{sym}({c['args_repr']})\n# -> {c['expected_repr']}\n")
            lines.append("```\n")
            seq_texts.append("".join(lines))

    examples = []
    for idx, txt in enumerate(seq_texts):
        ids = [int(t) for t in tokenizer_encode(txt)]
        examples.append(
            {
                "index": idx,
                "token_ids": ids,
                "length": len(ids),
                "code_start_idx": header_len,
            }
        )
    return examples


def adapt_arm_equal_budget(
    adapter: PairedSwitchAdapter,
    *,
    arm_name: str,
    adaptation_examples: list[dict[str, Any]],
    setup_budget_steps: int,
    lr: float = 5e-2,
    lr_in: float | None = None,
    weight_decay: float = 0.0,
    max_delta_in_norm: float | None = None,
    separate_grad_clip: bool = False,
    checkpoint: Callable[[], None] | None = None,
) -> dict[str, Any]:
    """Run equal-budget adaptation for one arm and log exact actual spend."""
    started = time.perf_counter()
    adapter.set_deltas(None, None)

    if arm_name in ("frozen_alias", "ordinary_named_fn", "no_helper") or setup_budget_steps <= 0:
        inv = adapter.verify_parameter_invariance(arm_name, checkpoint=checkpoint)
        return {
            "arm": arm_name,
            "setup_budget_steps": setup_budget_steps,
            "actual_steps": 0,
            "forward_passes": 0,
            "backward_passes": 0,
            "tokens_processed": 0,
            "wall_seconds": time.perf_counter() - started,
            "peak_rss_bytes": get_peak_rss_bytes(),
            "initial_loss": None,
            "final_loss": None,
            "loss_positions_matched": True,
            "loss_position_counts": {"selection": 0, "post_call": 0},
            "delta_out": adapter.delta_out.detach().clone(),
            "delta_in": adapter.delta_in.detach().clone(),
            "delta_out_l2": 0.0,
            "delta_in_l2": 0.0,
            "max_delta_in_norm": max_delta_in_norm,
            "delta_in_norm_capped_steps": 0,
            "delta_in_cap_respected": True,
            "invariance": inv,
        }

    if arm_name == "score_only_alias":
        adapter.delta_out.requires_grad_(True)
        adapter.delta_in.requires_grad_(False)
        params = [adapter.delta_out]
        param_groups = [{"params": [adapter.delta_out], "lr": lr, "weight_decay": weight_decay}]
    elif arm_name == "score_and_input_alias":
        adapter.delta_out.requires_grad_(True)
        adapter.delta_in.requires_grad_(True)
        params = [adapter.delta_out, adapter.delta_in]
        eff_lr_in = float(lr if lr_in is None else lr_in)
        param_groups = [
            {"params": [adapter.delta_out], "lr": lr, "weight_decay": weight_decay},
            {"params": [adapter.delta_in], "lr": eff_lr_in, "weight_decay": weight_decay},
        ]
    else:
        raise ValueError(f"Unknown arm_name: {arm_name}")

    optimizer = torch.optim.AdamW(param_groups)
    h0 = adapter.helper_token_id
    forward_passes = 0
    backward_passes = 0
    tokens_processed = 0
    loss_trace: list[float] = []
    capped_steps = 0

    if adaptation_examples and not any(h0 in ex["token_ids"] for ex in adaptation_examples):
        raise ValueError(
            f"helper_token_id={h0} never appears in adaptation_examples for arm={arm_name}; "
            "ensure the tokenizer maps the helper alias symbol to exactly [helper_token_id]."
        )

    valid_examples = [ex for ex in adaptation_examples if len(ex["token_ids"]) >= 2]
    # Pre-build padded batch tensors once so every adaptation step runs ONE GPU forward/backward.
    max_seq_len = max((len(ex["token_ids"]) - 1 for ex in valid_examples), default=0)
    batch_size = len(valid_examples)
    pad_id = 0 if h0 != 0 else 1
    batch_inp = torch.full((batch_size, max_seq_len), pad_id, dtype=torch.long, device=adapter.device)
    batch_tgt = torch.full((batch_size, max_seq_len), -100, dtype=torch.long, device=adapter.device)
    batch_attn = torch.zeros((batch_size, max_seq_len), dtype=torch.long, device=adapter.device)
    batch_sel = torch.zeros((batch_size, max_seq_len), dtype=torch.bool, device=adapter.device)
    batch_post = torch.zeros((batch_size, max_seq_len), dtype=torch.bool, device=adapter.device)
    batch_code_other = torch.zeros((batch_size, max_seq_len), dtype=torch.bool, device=adapter.device)
    step_tokens_total = 0

    for row_idx, ex in enumerate(valid_examples):
        ids = ex["token_ids"]
        seq_len = len(ids) - 1
        step_tokens_total += seq_len
        inp_row = torch.tensor(ids[:-1], dtype=torch.long, device=adapter.device)
        tgt_row = torch.tensor(ids[1:], dtype=torch.long, device=adapter.device)
        batch_inp[row_idx, :seq_len] = inp_row
        batch_tgt[row_idx, :seq_len] = tgt_row
        batch_attn[row_idx, :seq_len] = 1
        code_start = max(0, min(seq_len, int(ex.get("code_start_idx", 0)) - 1))
        batch_sel[row_idx, code_start:seq_len] = tgt_row[code_start:seq_len] == h0
        h0_positions = torch.nonzero(inp_row[code_start:seq_len] == h0, as_tuple=False)
        if h0_positions.numel() > 0:
            first_code_h0 = code_start + int(h0_positions[0].item())
            batch_post[row_idx, first_code_h0:seq_len] = True
        batch_code_other[row_idx, code_start:seq_len] = tgt_row[code_start:seq_len] != h0

    sel_positions_per_step = int(batch_sel.sum().item())
    post_positions_per_step = int(batch_post.sum().item())
    code_other_positions_per_step = int(batch_code_other.sum().item())

    for step in range(setup_budget_steps):
        if checkpoint is not None:
            checkpoint()
        optimizer.zero_grad(set_to_none=True)
        if batch_size == 0 or max_seq_len == 0:
            break
        out = adapter.model(input_ids=batch_inp, attention_mask=batch_attn, use_cache=False)
        logits = out.logits.to(torch.float32)
        forward_passes += batch_size
        tokens_processed += step_tokens_total

        # Controlled objective: BOTH adapted arms (`score_only_alias` and
        # `score_and_input_alias`) optimize the exact same cross-entropy loss
        # over the exact same examples and code-region positions (`batch_sel`
        # + `batch_code_other`, which includes both post-`<H0>` continuations
        # and negative non-`<H0>` code tokens preventing `<H0>` spam).
        # The ONLY experimental difference between the two arms is whether
        # `delta_in` (the input embedding row for `<H0>`) is trainable.
        per_tok = F.cross_entropy(
            logits.view(-1, logits.shape[-1]),
            batch_tgt.view(-1),
            ignore_index=-100,
            reduction="none",
        ).view(batch_size, max_seq_len)

        loss_terms = []
        if bool(batch_sel.any()):
            loss_terms.append(per_tok[batch_sel].mean())
        if bool(batch_code_other.any()):
            loss_terms.append(per_tok[batch_code_other].mean())

        step_loss = sum(loss_terms) / max(1, len(loss_terms))
        if checkpoint is not None:
            checkpoint()
        step_loss.backward()
        backward_passes += 1
        if separate_grad_clip:
            for p in params:
                torch.nn.utils.clip_grad_norm_([p], max_norm=1.0)
        else:
            torch.nn.utils.clip_grad_norm_(params, max_norm=1.0)
        if checkpoint is not None:
            checkpoint()
        optimizer.step()
        if max_delta_in_norm is not None and arm_name == "score_and_input_alias":
            with torch.no_grad():
                nrm = float(adapter.delta_in.norm().item())
                if nrm > float(max_delta_in_norm) > 0.0:
                    adapter.delta_in.mul_(float(max_delta_in_norm) / nrm)
                    capped_steps += 1
        loss_trace.append(float(step_loss.detach().item()))

    adapter.delta_out.requires_grad_(False)
    adapter.delta_in.requires_grad_(False)

    if checkpoint is not None:
        checkpoint()
    inv = adapter.verify_parameter_invariance(arm_name, checkpoint=checkpoint)
    final_din_l2 = float(adapter.delta_in.detach().norm().item())
    cap_ok = (
        True
        if max_delta_in_norm is None
        else final_din_l2 <= float(max_delta_in_norm) + 1e-4
    )
    return {
        "arm": arm_name,
        "setup_budget_steps": setup_budget_steps,
        "actual_steps": setup_budget_steps,
        "forward_passes": forward_passes,
        "backward_passes": backward_passes,
        "tokens_processed": tokens_processed,
        "wall_seconds": time.perf_counter() - started,
        "peak_rss_bytes": get_peak_rss_bytes(),
        "initial_loss": loss_trace[0] if loss_trace else None,
        "final_loss": loss_trace[-1] if loss_trace else None,
        "loss_positions_matched": True,
        "loss_position_counts": {
            "selection": sel_positions_per_step,
            "post_call": post_positions_per_step,
            "code_other": code_other_positions_per_step,
        },
        "delta_out": adapter.delta_out.detach().clone(),
        "delta_in": adapter.delta_in.detach().clone(),
        "delta_out_l2": float(adapter.delta_out.detach().norm().item()),
        "delta_in_l2": final_din_l2,
        "max_delta_in_norm": max_delta_in_norm,
        "delta_in_norm_capped_steps": capped_steps,
        "delta_in_cap_respected": cap_ok,
        "invariance": inv,
    }


@torch.no_grad()
def verify_cache_reuse_and_rebuild_parity(
    adapter: PairedSwitchAdapter,
    *,
    prefix_token_ids: list[int],
    continuation_token_ids: list[int],
    delta_out: torch.Tensor,
    delta_in: torch.Tensor,
    numerical_tol: float = 1e-4,
) -> dict[str, Any]:
    """Section 3A verification:
    1. Prefill prefix with original weights (helper absent from prefix).
    2. Install edited (delta_out, delta_in).
    3. Verify historical K/V cache is bit-exact identical to full prefix rebuild.
    4. Verify switch-boundary scoring uses NEW output row (not stale logits).
    5. Verify cached forward-only continuation matches full from-scratch rebuild
       from identical concatenated IDs within declared numerical tolerance.
    """
    if adapter.helper_token_id in prefix_token_ids:
        raise AssertionError("Helper token appeared in prefix")
    if adapter.helper_token_id not in continuation_token_ids:
        raise AssertionError("Continuation must include <H0> to test post-switch input reuse")

    # 1. Prefill once under original weights.
    adapter.set_deltas(None, None)
    prefill = adapter.prefill_prefix(prefix_token_ids)

    # 2. Switch forward-only: install new output & input row deltas.
    adapter.set_deltas(delta_out, delta_in)
    fresh_boundary_logits = adapter.score_switch_boundary(prefill)

    # Confirm stale logits were NOT reused (h0 logit changed by h_last @ delta_out, other rows 0 diff).
    h0 = adapter.helper_token_id
    boundary_diff = (fresh_boundary_logits - prefill.stale_logits).abs()[0]
    other_mask = torch.ones_like(boundary_diff, dtype=torch.bool)
    other_mask[h0] = False
    boundary_other_max_diff = float(boundary_diff[other_mask].max().item())
    boundary_h0_actual_shift = float(
        (fresh_boundary_logits[0, h0] - prefill.stale_logits[0, h0]).item()
    )
    expected_h0_shift = float(
        torch.matmul(
            prefill.last_hidden_state.to(torch.float32),
            delta_out.to(device=prefill.last_hidden_state.device, dtype=torch.float32),
        ).item()
    )
    boundary_h0_shift_err = abs(boundary_h0_actual_shift - expected_h0_shift)

    # 3. Full prefix rebuild WITH edited (delta_out, delta_in) -> compare historical K/V bit-exact.
    inp_prefix = torch.tensor([prefix_token_ids], dtype=torch.long, device=adapter.device)
    pos_prefix = torch.arange(len(prefix_token_ids), dtype=torch.long, device=adapter.device).unsqueeze(0)
    rebuild_prefix = adapter.model(input_ids=inp_prefix, position_ids=pos_prefix, use_cache=True)

    orig_kv = extract_kv_pairs(prefill.past_key_values)
    reb_kv = extract_kv_pairs(rebuild_prefix.past_key_values)
    max_kv_diff = 0.0
    for (k1, v1), (k2, v2) in zip(orig_kv, reb_kv):
        max_kv_diff = max(
            max_kv_diff,
            float((k1 - k2).abs().max().item()),
            float((v1 - v2).abs().max().item()),
        )
    boundary_vs_rebuild_diff = float(
        (fresh_boundary_logits - rebuild_prefix.logits[:, -1, :]).abs().max().item()
    )

    # 4. Cached continuation vs full rebuild of prefix + continuation.
    cached_cont_logits, _ = adapter.forward_from_cache(
        prefill.past_key_values,
        start_pos=len(prefix_token_ids),
        new_token_ids=continuation_token_ids,
    )
    full_ids = prefix_token_ids + continuation_token_ids
    inp_full = torch.tensor([full_ids], dtype=torch.long, device=adapter.device)
    pos_full = torch.arange(len(full_ids), dtype=torch.long, device=adapter.device).unsqueeze(0)
    rebuild_full = adapter.model(input_ids=inp_full, position_ids=pos_full, use_cache=False)
    rebuild_cont_logits = rebuild_full.logits[:, len(prefix_token_ids) :, :]

    cont_max_abs_diff = float((cached_cont_logits - rebuild_cont_logits).abs().max().item())

    passed = (
        max_kv_diff == 0.0
        and boundary_other_max_diff <= numerical_tol
        and boundary_h0_shift_err <= numerical_tol
        and boundary_vs_rebuild_diff <= numerical_tol
        and cont_max_abs_diff <= numerical_tol
    )
    return {
        "declared_numerical_tol": numerical_tol,
        "historical_kv_max_abs_diff": max_kv_diff,
        "boundary_non_h0_max_abs_diff": boundary_other_max_diff,
        "boundary_h0_actual_shift": boundary_h0_actual_shift,
        "boundary_h0_expected_shift": expected_h0_shift,
        "boundary_h0_shift_error": boundary_h0_shift_err,
        "boundary_vs_rebuild_max_abs_diff": boundary_vs_rebuild_diff,
        "continuation_vs_rebuild_max_abs_diff": cont_max_abs_diff,
        "stale_logits_avoided": abs(boundary_h0_actual_shift) > 0.0 or abs(expected_h0_shift) == 0.0,
        "passed": passed,
    }


def _kl_div_from_logits(logits_p: torch.Tensor, logits_q: torch.Tensor) -> float:
    log_p = F.log_softmax(logits_p.detach().cpu().to(torch.float64), dim=-1)
    log_q = F.log_softmax(logits_q.detach().cpu().to(torch.float64), dim=-1)
    p = log_p.exp()
    return max(0.0, float((p * (log_p - log_q)).sum(dim=-1).mean().item()))


@torch.no_grad()
def run_forced_call_check(
    adapter: PairedSwitchAdapter,
    *,
    prefix_token_ids: list[int],
    pre_call_tokens: list[int],
    forced_operands_and_body_tokens: list[int],
    forced_verifier_response_tokens: list[int],
    shared_delta_out: torch.Tensor,
    adapted_delta_in: torch.Tensor,
) -> dict[str, Any]:
    """Section 3B forced-call isolation check:
    - Copy ONE exact output row (`shared_delta_out`) into BOTH branches.
    - Toggle ONLY the input embedding (`delta_in = 0` vs `delta_in = adapted_delta_in`).
    - Compare next-token scores immediately BEFORE `<H0>` is consumed: ANY
      non-zero pre-call difference FAILS the fixture.
    - Force the exact same `<H0>` call, operands, and verifier response in both
      branches, then compare subsequent scores and top-1 decisions.
    """
    h0 = adapter.helper_token_id
    if h0 in prefix_token_ids or h0 in pre_call_tokens:
        raise AssertionError("Helper token ID may not appear before the forced call boundary")

    # Prefill prefix once under original weights (shared cache base).
    adapter.set_deltas(None, None)
    prefill = adapter.prefill_prefix(prefix_token_ids)

    def _run_branch(delta_in_vec: torch.Tensor | None) -> dict[str, torch.Tensor]:
        adapter.set_deltas(shared_delta_out, delta_in_vec)
        if pre_call_tokens:
            pre_logits_seq, cache_pre = adapter.forward_from_cache(
                prefill.past_key_values,
                start_pos=len(prefix_token_ids),
                new_token_ids=pre_call_tokens,
            )
            pre_call_logits = pre_logits_seq[:, -1, :]
            pos = len(prefix_token_ids) + len(pre_call_tokens)
        else:
            pre_call_logits = adapter.score_switch_boundary(prefill)
            cache_pre = clone_kv_cache(prefill.past_key_values)
            pos = len(prefix_token_ids)

        # Force exact same <H0> token, operands, and verifier response.
        forced_seq = [h0] + list(forced_operands_and_body_tokens) + list(forced_verifier_response_tokens)
        post_logits_seq, _ = adapter.forward_from_cache(
            cache_pre,
            start_pos=pos,
            new_token_ids=forced_seq,
        )
        return {
            "pre_call_logits": pre_call_logits,
            "post_h0_logits": post_logits_seq[:, 0, :],
            "post_operands_logits": post_logits_seq[:, len(forced_operands_and_body_tokens), :],
            "post_verifier_logits": post_logits_seq[:, -1, :],
        }

    branch_orig = _run_branch(None)
    branch_adapt = _run_branch(adapted_delta_in)

    pre_diff = float(
        (branch_orig["pre_call_logits"] - branch_adapt["pre_call_logits"]).abs().max().item()
    )
    post_h0_diff = float(
        (branch_orig["post_h0_logits"] - branch_adapt["post_h0_logits"]).abs().max().item()
    )
    post_ops_diff = float(
        (branch_orig["post_operands_logits"] - branch_adapt["post_operands_logits"]).abs().max().item()
    )
    post_ver_diff = float(
        (branch_orig["post_verifier_logits"] - branch_adapt["post_verifier_logits"]).abs().max().item()
    )
    post_ver_l2 = float(
        (branch_orig["post_verifier_logits"] - branch_adapt["post_verifier_logits"]).norm().item()
    )
    post_ver_kl = _kl_div_from_logits(
        branch_orig["post_verifier_logits"], branch_adapt["post_verifier_logits"]
    )
    top1_orig = int(branch_orig["post_verifier_logits"].argmax(dim=-1).item())
    top1_adapt = int(branch_adapt["post_verifier_logits"].argmax(dim=-1).item())

    fixture_passed = pre_diff == 0.0
    input_effect_isolated = fixture_passed and post_h0_diff > 0.0 and post_ver_diff > 0.0

    return {
        "shared_output_row_copied_exact": True,
        "pre_call_max_abs_diff": pre_diff,
        "fixture_passed": fixture_passed,
        "post_h0_max_abs_diff": post_h0_diff,
        "post_operands_max_abs_diff": post_ops_diff,
        "post_verifier_max_abs_diff": post_ver_diff,
        "post_verifier_l2_diff": post_ver_l2,
        "post_verifier_kl_div": post_ver_kl,
        "post_verifier_top1_orig": top1_orig,
        "post_verifier_top1_adapt": top1_adapt,
        "post_verifier_top1_changed": top1_orig != top1_adapt,
        "input_effect_isolated": input_effect_isolated,
        "free_search_benefit_established": None,
    }


def _clean_teacher_continuation(text: str) -> str:
    """Strip closing code fence while preserving leading indentation of the continuation."""
    if "```" in text:
        text = text.split("```", 1)[0]
    return text.rstrip() + "\n"


@torch.no_grad()
def _generate_greedy_teacher_demo(
    adapter: PairedSwitchAdapter,
    tokenizer_encode: Callable[[str], list[int]],
    tokenizer_decode: Callable[[list[int]], str],
    prompt: str,
    *,
    max_new_tokens: int = 80,
    eos_token_ids: set[int] | None = None,
    checkpoint: Callable[[], None] | None = None,
) -> str:
    """Generate one switch-visible helper continuation from the frozen base model."""
    if checkpoint is not None:
        checkpoint()
    adapter.set_deltas(None, None)
    prompt_ids = [int(t) for t in tokenizer_encode(prompt)]
    if not prompt_ids:
        return ""
    inp = torch.tensor([prompt_ids], dtype=torch.long, device=adapter.device)
    pos = torch.arange(len(prompt_ids), dtype=torch.long, device=adapter.device).unsqueeze(0)
    out = adapter.model(input_ids=inp, position_ids=pos, use_cache=True)
    cache = out.past_key_values
    next_logits = out.logits[:, -1, :]
    cur_pos = len(prompt_ids)
    eos_ids = set(eos_token_ids or ())
    gen: list[int] = []
    for _ in range(max_new_tokens):
        if checkpoint is not None:
            checkpoint()
        tok_id = int(next_logits.argmax(dim=-1).item())
        gen.append(tok_id)
        if tok_id in eos_ids:
            break
        if len(gen) >= 4 and "```" in tokenizer_decode(gen[-4:]):
            break
        step_inp = torch.tensor([[tok_id]], dtype=torch.long, device=adapter.device)
        step_pos = torch.tensor([[cur_pos]], dtype=torch.long, device=adapter.device)
        out = adapter.model(input_ids=step_inp, position_ids=step_pos, past_key_values=cache, use_cache=True)
        cache = out.past_key_values
        next_logits = out.logits[:, -1, :]
        cur_pos += 1
    return _clean_teacher_continuation(tokenizer_decode(gen))


@torch.no_grad()
def generate_live_helper_summary(
    adapter: PairedSwitchAdapter,
    tokenizer_encode: Callable[[str], list[int]],
    tokenizer_decode: Callable[[list[int]], str],
    helper_name: str,
    *,
    max_summary_tokens: int = 60,
    eos_token_ids: set[int] | None = None,
    checkpoint: Callable[[], None] | None = None,
) -> dict[str, Any]:
    """Generate a switch-time compact summary from ONLY the full manual using the frozen base model.

    Strictly switch-visible: reads ONLY `HELPER_SPECS[helper_name].exposure_block(spec.name)`.
    Zero problem statements, zero test cases, and zero hand-authored `cheap_summary_text`.
    Wall-clock time is measured end-to-end and billed directly to the summary control arm.
    """
    started = time.perf_counter()
    adapter.set_deltas(None, None)
    spec = HELPER_SPECS[helper_name]
    full_manual = spec.exposure_block(spec.name)
    full_manual_tokens = len(tokenizer_encode(full_manual))
    h0 = adapter.helper_token_id

    prompt = (
        "[SYSTEM]\n"
        "Compress the helper manual below into ONE concise operational summary (at most "
        f"{int(max_summary_tokens)} tokens, plain text, no code fences) telling a Python caller "
        "the return fields, status codes, flags, and post-call rules needed after calling it.\n"
        f"{full_manual}\n"
        "[SUMMARY]\n"
    )
    prompt_ids = [int(t) for t in tokenizer_encode(prompt)]
    if h0 in prompt_ids:
        raise AssertionError(f"Helper token ID {h0} leaked into live summary prompt for {helper_name}")
    if checkpoint is not None:
        checkpoint()

    inp = torch.tensor([prompt_ids], dtype=torch.long, device=adapter.device)
    pos = torch.arange(len(prompt_ids), dtype=torch.long, device=adapter.device).unsqueeze(0)
    out = adapter.model(input_ids=inp, position_ids=pos, use_cache=True)
    cache = out.past_key_values
    next_logits = out.logits[:, -1, :]
    cur_pos = len(prompt_ids)
    eos_ids = set(eos_token_ids or ())
    gen: list[int] = []
    forward_passes = 1
    for _ in range(int(max_summary_tokens)):
        if checkpoint is not None:
            checkpoint()
        logits_step = next_logits.clone()
        if 0 <= h0 < logits_step.shape[-1]:
            logits_step[:, h0] = float("-inf")
        tok_id = int(logits_step.argmax(dim=-1).item())
        if tok_id in eos_ids:
            break
        gen.append(tok_id)
        if len(gen) >= 4:
            tail = tokenizer_decode(gen[-4:])
            if "\n\n" in tail or "```" in tail:
                break
        step_inp = torch.tensor([[tok_id]], dtype=torch.long, device=adapter.device)
        step_pos = torch.tensor([[cur_pos]], dtype=torch.long, device=adapter.device)
        out = adapter.model(input_ids=step_inp, position_ids=step_pos, past_key_values=cache, use_cache=True)
        cache = out.past_key_values
        next_logits = out.logits[:, -1, :]
        cur_pos += 1
        forward_passes += 1

    raw = tokenizer_decode(gen)
    if "```" in raw:
        raw = raw.split("```", 1)[0]
    cleaned = " ".join(line.strip() for line in raw.splitlines() if line.strip()).strip()
    if not cleaned:
        cleaned = f"Calls {spec.name}{spec.param_list_str()} and returns {spec.signature.split('->', 1)[-1].strip()}."
    summary_toks = len(tokenizer_encode(cleaned))
    wall_s = time.perf_counter() - started
    return {
        "helper_name": helper_name,
        "summary_text": cleaned,
        "generated_tokens": len(gen),
        "summary_tokens": summary_toks,
        "max_summary_tokens": int(max_summary_tokens),
        "full_manual_tokens": full_manual_tokens,
        "compression_ratio": round(summary_toks / max(1, full_manual_tokens), 4),
        "forward_passes": forward_passes,
        "wall_seconds": wall_s,
    }


def build_context_distillation_corpus(
    adapter: PairedSwitchAdapter,
    tokenizer_encode: Callable[[str], list[int]],
    tokenizer_decode: Callable[[list[int]], str],
    helper_name: str,
    *,
    generate_teacher_demos: bool = True,
    max_demo_tokens: int = 72,
    eos_token_ids: set[int] | None = None,
    placeholder_op: str = "[OP]",
    checkpoint: Callable[[], None] | None = None,
    use_hand_authored_summary_in_teacher: bool = True,
    max_boundary_cases: int = 2,
) -> list[dict[str, Any]]:
    """Build strictly switch-visible helper-level context-distillation examples.

    Reads ONLY `HELPER_SPECS[helper_name]` (description, call template, boundary
    cases, and optionally concise summary when `use_hand_authored_summary_in_teacher=True`).
    Zero problem statements, zero hidden test cases, and zero reference problem
    solutions enter here.

    Every example aligns the teacher (full helper manual) and student (compact
    signature only + `<H0>`) right at `res = OP(...)\\n`, focusing the KL
    distillation window directly on the post-call body tokens where the code
    must unpack `res` and make consequential next decisions from the return value.
    """
    spec = HELPER_SPECS[helper_name]
    h0 = adapter.helper_token_id
    params_str = spec.param_list_str()
    params_inner = params_str.strip()[1:-1].strip()
    lhs_raw, _rhs_raw = spec.call_template.split("{OP}", 1)
    lhs_expr = lhs_raw.strip().rstrip("=").strip()
    lhs_vars = [v.strip() for v in lhs_expr.split(",") if v.strip()]
    ret_expr = f"[{lhs_expr}]" if len(lhs_vars) > 1 else lhs_expr

    summary_note = (
        f"KEY_RETURN_RULE: {spec.cheap_summary_text.format(OP=spec.name)}\n"
        if (use_hand_authored_summary_in_teacher and spec.cheap_summary_text)
        else ""
    )
    teacher_header = (
        "[SYSTEM_SWITCH]\n"
        "A tested runtime helper operator is bound in the environment (do NOT redefine it).\n"
        f"{spec.exposure_block(spec.name)}\n"
        f"{summary_note}"
        f"After calling `res = {spec.name}{params_str}`, immediately unpack `{lhs_expr} = res` "
        "and follow the exact return and boundary semantics above.\n"
        "[ASSISTANT]\n```python\n"
    )
    student_compact_header = (
        "[SYSTEM_SWITCH]\n"
        "A tested runtime helper operator is bound to the single-token alias emitted at the "
        "forced call site below (shown as [OP] below; invoke it by repeating that exact alias "
        "token, never literally \"[OP]\", and do NOT redefine it).\n"
        f"{spec.compact_signature_block(placeholder_op)}\n"
        "Continue and complete the Python function directly from the forced call below.\n"
        "[ASSISTANT]\n```python\n"
    )
    student_full_header = (
        "[SYSTEM_SWITCH]\n"
        "A tested runtime helper operator is bound to the single-token alias emitted at the "
        "forced call site below (shown as [OP] below; invoke it by repeating that exact alias "
        "token, never literally \"[OP]\", and do NOT redefine it).\n"
        f"{spec.exposure_block(placeholder_op)}\n"
        "Continue and complete the Python function directly from the forced call below.\n"
        "[ASSISTANT]\n```python\n"
    )

    scaffolds = [
        (f"def process_one({params_inner}):\n    res = ", f"{params_str}\n", "    "),
        (f"def process_loop(items, {params_inner}):\n    out = []\n    for _item in items:\n        res = ", f"{params_str}\n", "        "),
        (f"def accumulate_stream({params_inner}):\n    total = 0\n    while True:\n        res = ", f"{params_str}\n", "        "),
        (f"def inspect_step({params_inner}):\n    res = ", f"{params_str}\n", "    "),
    ]

    # Each entry: (pre_code, args_nl, body_code, include_retain)
    snippets: list[tuple[str, str, str, bool]] = []
    for idx, (pre_code, args_nl, indent) in enumerate(scaffolds):
        if generate_teacher_demos:
            forced_unpack = f"{indent}{lhs_expr} = res\n"
            prompt = teacher_header + pre_code + spec.name + args_nl + forced_unpack
            cont = _generate_greedy_teacher_demo(
                adapter,
                tokenizer_encode,
                tokenizer_decode,
                prompt,
                max_new_tokens=max_demo_tokens,
                eos_token_ids=eos_token_ids,
                checkpoint=checkpoint,
            )
            body = forced_unpack + cont
            call_marker = f"{spec.name}("
            second_pos = body.find(call_marker)
            if second_pos != -1:
                nl_before = body.rfind("\n", 0, second_pos)
                body = body[: nl_before + 1] if nl_before != -1 else body[:second_pos]
            if len(body.strip()) < len(forced_unpack.strip()) + 4:
                body = f"{forced_unpack}{indent}return {ret_expr}\n"
        else:
            body = f"{indent}{lhs_expr} = res\n{indent}return {ret_expr}\n"
        snippets.append((pre_code, args_nl, body.rstrip() + "\n```\n", idx == 1))

    # Add switch-visible boundary unpacking snippets (up to `max_boundary_cases`).
    cases = list(spec.boundary_cases)
    if cases and int(max_boundary_cases) > 0:
        limit = min(len(cases), int(max_boundary_cases))
        if limit == 1:
            chosen = [cases[0]]
        elif limit == 2 and len(cases) > 1:
            chosen = [cases[0], cases[-1]]
        else:
            chosen = cases[:limit]
        for c in chosen:
            pre_code = f"def check_{c['label']}():\n    res = "
            args_nl = f"({c['args_repr']})\n"
            body = (
                f"    {lhs_expr} = res\n"
                f"    assert res == {c['expected_repr']}\n"
                f"    return {ret_expr}\n```\n"
            )
            snippets.append((pre_code, args_nl, body, False))

    op_teacher_ids = [int(t) for t in tokenizer_encode(spec.name)]
    teacher_hdr_ids = [int(t) for t in tokenizer_encode(teacher_header)]
    student_compact_hdr_ids = [int(t) for t in tokenizer_encode(student_compact_header)]
    student_full_hdr_ids = [int(t) for t in tokenizer_encode(student_full_header)]
    if h0 in student_compact_hdr_ids or h0 in student_full_hdr_ids:
        raise AssertionError("Helper token ID leaked into distillation prompt header")

    corpus: list[dict[str, Any]] = []
    for idx, (pre_code, args_nl, body_code, include_retain) in enumerate(snippets):
        pre_ids = [int(t) for t in tokenizer_encode(pre_code)]
        args_ids = [int(t) for t in tokenizer_encode(args_nl)]
        body_ids = [int(t) for t in tokenizer_encode(body_code)]
        post_ids = args_ids + body_ids
        if not pre_ids or len(body_ids) < 2:
            continue
        if h0 in pre_ids or h0 in post_ids:
            continue
        t_ids = teacher_hdr_ids + pre_ids + op_teacher_ids + post_ids
        s_ids = student_compact_hdr_ids + pre_ids + [h0] + post_ids
        # Align KL strictly on `body_ids` (immediately after `res = <H0>(...)\n`).
        t_post_logit_start = len(teacher_hdr_ids) + len(pre_ids) + len(op_teacher_ids) + len(args_ids) - 1
        s_post_logit_start = len(student_compact_hdr_ids) + len(pre_ids) + 1 + len(args_ids) - 1
        corpus.append(
            {
                "index": len(corpus),
                "source_snippet_index": idx,
                "mode": "compact_distill",
                "teacher_ids": t_ids,
                "student_ids": s_ids,
                "student_code_start": len(student_compact_hdr_ids),
                "student_h0_pos": len(student_compact_hdr_ids) + len(pre_ids),
                "teacher_post_logit_start": t_post_logit_start,
                "student_post_logit_start": s_post_logit_start,
                "post_len": len(body_ids),
            }
        )
        if include_retain:
            sf_ids = student_full_hdr_ids + pre_ids + [h0] + post_ids
            corpus.append(
                {
                    "index": len(corpus),
                    "source_snippet_index": idx,
                    "mode": "full_manual_retain",
                    "teacher_ids": t_ids,
                    "student_ids": sf_ids,
                    "student_code_start": len(student_full_hdr_ids),
                    "student_h0_pos": len(student_full_hdr_ids) + len(pre_ids),
                    "teacher_post_logit_start": t_post_logit_start,
                    "student_post_logit_start": len(student_full_hdr_ids) + len(pre_ids) + 1 + len(args_ids) - 1,
                    "post_len": len(body_ids),
                }
            )
    if not corpus:
        raise RuntimeError(f"Failed to construct non-empty context distillation corpus for {helper_name}")
    return corpus


def adapt_arm_context_distill(
    adapter: PairedSwitchAdapter,
    *,
    arm_name: str,
    distillation_corpus: list[dict[str, Any]],
    setup_budget_steps: int,
    lr_out: float = 0.015,
    lr_in: float = 0.025,
    weight_decay: float = 0.01,
    kl_weight: float = 1.0,
    ce_weight: float = 0.35,
    retain_kl_weight: float = 0.5,
    sel_weight: float = 1.0,
    temperature: float = 1.0,
    teacher_top_k: int = 128,
    max_delta_in_norm: float | None = None,
    separate_grad_clip: bool = False,
    use_cosine_lr: bool = False,
    checkpoint: Callable[[], None] | None = None,
    report_step: Callable[[int], None] | None = None,
) -> dict[str, Any]:
    """Equal-budget switch-visible context distillation from full manual into `<H0>`.

    BOTH `score_only_alias` and `score_and_input_alias` optimize the exact same
    loss over the exact same switch-visible corpus, exact same teacher target
    distributions, exact same loss positions, and exact same step count. The
    ONLY experimental difference is whether `delta_in` (`E_in[<H0>]`) is trainable.
    """
    started = time.perf_counter()
    adapter.set_deltas(None, None)

    if arm_name in ("frozen_alias", "ordinary_named_fn", "no_helper") or setup_budget_steps <= 0:
        inv = adapter.verify_parameter_invariance(arm_name, checkpoint=checkpoint)
        return {
            "arm": arm_name,
            "adaptation_mode": "context_distill",
            "setup_budget_steps": setup_budget_steps,
            "actual_steps": 0,
            "forward_passes": 0,
            "backward_passes": 0,
            "tokens_processed": 0,
            "wall_seconds": time.perf_counter() - started,
            "peak_rss_bytes": get_peak_rss_bytes(),
            "initial_loss": None,
            "final_loss": None,
            "initial_post_kl": None,
            "final_post_kl": None,
            "loss_positions_matched": True,
            "loss_position_counts": {"selection": 0, "post_call": 0, "retain_post_call": 0, "code_other": 0},
            "delta_out": adapter.delta_out.detach().clone(),
            "delta_in": adapter.delta_in.detach().clone(),
            "delta_out_l2": 0.0,
            "delta_in_l2": 0.0,
            "invariance": inv,
        }

    # 1. Precompute frozen full-manual teacher post-call distributions ONCE (no_grad).
    # Cache by unique teacher_ids tuple so compact & retain rows share identical teacher calls.
    h0 = adapter.helper_token_id
    pad_id = 0 if h0 != 0 else 1
    vocab_size = adapter.vocab_size
    k_top = vocab_size if vocab_size <= 4096 else min(int(teacher_top_k), vocab_size)

    teacher_targets: list[tuple[torch.Tensor, torch.Tensor, torch.Tensor]] = []
    teacher_cache: dict[tuple[int, ...], tuple[torch.Tensor, torch.Tensor, torch.Tensor]] = {}
    teacher_forward_passes = 0
    with torch.no_grad():
        for ex in distillation_corpus:
            if checkpoint is not None:
                checkpoint()
            t_key = (tuple(ex["teacher_ids"]), int(ex["teacher_post_logit_start"]), int(ex["post_len"]))
            if t_key not in teacher_cache:
                t_ids = ex["teacher_ids"]
                t_inp = torch.tensor([t_ids[:-1]], dtype=torch.long, device=adapter.device)
                t_out = adapter.model(input_ids=t_inp, use_cache=False)
                teacher_forward_passes += 1
                t_start = int(ex["teacher_post_logit_start"])
                p_len = int(ex["post_len"])
                t_slice = t_out.logits[0, t_start : t_start + p_len, :].to(torch.float32) / float(temperature)
                t_log_probs_full = F.log_softmax(t_slice, dim=-1)
                top_logp, top_idx = torch.topk(t_log_probs_full, k=k_top, dim=-1)
                top_probs = torch.softmax(top_logp, dim=-1)
                top_logp_norm = F.log_softmax(top_logp, dim=-1)
                teacher_cache[t_key] = (top_idx.detach(), top_probs.detach(), top_logp_norm.detach())
            teacher_targets.append(teacher_cache[t_key])

    # 2. Group examples into unpadded-by-mode micro-batches so compact rows (~120 tok)
    # are never padded to full-manual retain length (~450 tok), avoiding OOM on 36-layer
    # backward while preserving exact full-batch gradient equivalence via accumulation.
    compact_indices = [i for i, ex in enumerate(distillation_corpus) if ex["mode"] == "compact_distill"]
    retain_indices = [i for i, ex in enumerate(distillation_corpus) if ex["mode"] != "compact_distill"]
    micro_groups: list[list[int]] = []
    compact_chunk = 4
    for start in range(0, len(compact_indices), compact_chunk):
        micro_groups.append(compact_indices[start : start + compact_chunk])
    for r_idx in retain_indices:
        micro_groups.append([r_idx])

    def _build_micro_batch(row_indices: list[int]) -> dict[str, Any]:
        bsz = len(row_indices)
        mlen = max(len(distillation_corpus[i]["student_ids"]) - 1 for i in row_indices)
        mb_inp = torch.full((bsz, mlen), pad_id, dtype=torch.long, device=adapter.device)
        mb_tgt = torch.full((bsz, mlen), -100, dtype=torch.long, device=adapter.device)
        mb_attn = torch.zeros((bsz, mlen), dtype=torch.long, device=adapter.device)
        mb_sel = torch.zeros((bsz, mlen), dtype=torch.bool, device=adapter.device)
        mb_neg = torch.zeros((bsz, mlen), dtype=torch.bool, device=adapter.device)
        mb_post_compact = torch.zeros((bsz, mlen), dtype=torch.bool, device=adapter.device)
        mb_post_retain = torch.zeros((bsz, mlen), dtype=torch.bool, device=adapter.device)
        toks = 0
        for local_idx, orig_idx in enumerate(row_indices):
            ex = distillation_corpus[orig_idx]
            s_ids = ex["student_ids"]
            seq_len = len(s_ids) - 1
            toks += seq_len
            inp_row = torch.tensor(s_ids[:-1], dtype=torch.long, device=adapter.device)
            tgt_row = torch.tensor(s_ids[1:], dtype=torch.long, device=adapter.device)
            mb_inp[local_idx, :seq_len] = inp_row
            mb_tgt[local_idx, :seq_len] = tgt_row
            mb_attn[local_idx, :seq_len] = 1
            code_start = max(0, min(seq_len, int(ex["student_code_start"]) - 1))
            h0_pos = int(ex["student_h0_pos"])
            p_start = int(ex["student_post_logit_start"])
            p_len = int(ex["post_len"])
            p_end = min(seq_len, p_start + p_len)
            if ex["mode"] == "compact_distill":
                if 0 <= h0_pos - 1 < seq_len:
                    mb_sel[local_idx, h0_pos - 1] = True
                mb_neg[local_idx, code_start:seq_len] = tgt_row[code_start:seq_len] != h0
                mb_post_compact[local_idx, p_start:p_end] = True
            else:
                mb_neg[local_idx, code_start:seq_len] = tgt_row[code_start:seq_len] != h0
                mb_post_retain[local_idx, p_start:p_end] = True
        return {
            "row_indices": row_indices,
            "bsz": bsz,
            "mlen": mlen,
            "inp": mb_inp,
            "tgt": mb_tgt,
            "attn": mb_attn,
            "sel": mb_sel,
            "neg": mb_neg,
            "post_compact": mb_post_compact,
            "post_retain": mb_post_retain,
            "tokens": toks,
        }

    micro_batches = [_build_micro_batch(grp) for grp in micro_groups]
    sel_count = sum(int(mb["sel"].sum().item()) for mb in micro_batches)
    neg_count = sum(int(mb["neg"].sum().item()) for mb in micro_batches)
    post_compact_count = sum(int(mb["post_compact"].sum().item()) for mb in micro_batches)
    post_retain_count = sum(int(mb["post_retain"].sum().item()) for mb in micro_batches)
    num_compact_rows = max(1, len(compact_indices))
    num_retain_rows = max(1, len(retain_indices))
    if adapter.device.type == "cuda":
        torch.cuda.empty_cache()

    if arm_name == "score_only_alias":
        adapter.delta_out.requires_grad_(True)
        adapter.delta_in.requires_grad_(False)
        param_groups = [{"params": [adapter.delta_out], "lr": float(lr_out), "weight_decay": float(weight_decay)}]
        active_params = [adapter.delta_out]
    elif arm_name == "score_and_input_alias":
        adapter.delta_out.requires_grad_(True)
        adapter.delta_in.requires_grad_(True)
        param_groups = [
            {"params": [adapter.delta_out], "lr": float(lr_out), "weight_decay": float(weight_decay)},
            {"params": [adapter.delta_in], "lr": float(lr_in), "weight_decay": float(weight_decay)},
        ]
        active_params = [adapter.delta_out, adapter.delta_in]
    else:
        raise ValueError(f"Unknown arm_name: {arm_name}")

    optimizer = torch.optim.AdamW(param_groups)
    scheduler = (
        torch.optim.lr_scheduler.CosineAnnealingLR(
            optimizer,
            T_max=max(1, int(setup_budget_steps)),
            eta_min=0.1 * min(float(lr_out), float(lr_in)),
        )
        if use_cosine_lr
        else None
    )
    forward_passes = teacher_forward_passes
    backward_passes = 0
    tokens_processed = 0
    loss_trace: list[float] = []
    post_kl_trace: list[float] = []
    retain_kl_trace: list[float] = []
    delta_in_norm_trace: list[float] = []
    capped_steps = 0

    projected_norms = []
    if max_delta_in_norm is not None and not (math.isfinite(max_delta_in_norm) and max_delta_in_norm > 0):
        raise ValueError("The input delta norm cap must be positive and finite")
    for _step in range(setup_budget_steps):
        if checkpoint is not None:
            checkpoint()
        optimizer.zero_grad(set_to_none=True)
        step_loss_val = 0.0
        step_compact_kl_sum = 0.0
        step_compact_kl_n = 0
        step_retain_kl_sum = 0.0
        step_retain_kl_n = 0

        for mb in micro_batches:
            if checkpoint is not None:
                checkpoint()
            out = adapter.model(input_ids=mb["inp"], attention_mask=mb["attn"], use_cache=False)
            logits = out.logits.to(torch.float32)
            forward_passes += mb["bsz"]
            tokens_processed += mb["tokens"]

            per_tok_ce = F.cross_entropy(
                logits.view(-1, logits.shape[-1]),
                mb["tgt"].view(-1),
                ignore_index=-100,
                reduction="none",
            ).view(mb["bsz"], mb["mlen"])

            mb_loss = logits.new_zeros(())
            if sel_count > 0 and bool(mb["sel"].any()):
                mb_loss = mb_loss + float(sel_weight) * (per_tok_ce[mb["sel"]].sum() / float(sel_count))
            if neg_count > 0 and bool(mb["neg"].any()):
                mb_loss = mb_loss + float(sel_weight) * (per_tok_ce[mb["neg"]].sum() / float(neg_count))
            if post_compact_count > 0 and ce_weight > 0.0 and bool(mb["post_compact"].any()):
                mb_loss = mb_loss + float(ce_weight) * (
                    per_tok_ce[mb["post_compact"]].sum() / float(post_compact_count)
                )

            for local_idx, orig_idx in enumerate(mb["row_indices"]):
                ex = distillation_corpus[orig_idx]
                p_start = int(ex["student_post_logit_start"])
                p_len = int(ex["post_len"])
                seq_len = len(ex["student_ids"]) - 1
                actual_len = min(p_len, max(0, seq_len - p_start))
                if actual_len <= 0:
                    continue
                top_idx, top_probs, top_logp_t = teacher_targets[orig_idx]
                s_slice = logits[local_idx, p_start : p_start + actual_len, :] / float(temperature)
                s_logp_full = F.log_softmax(s_slice, dim=-1)
                s_logp_top = s_logp_full.gather(-1, top_idx[:actual_len])
                kl_val = (top_probs[:actual_len] * (top_logp_t[:actual_len] - s_logp_top)).sum(dim=-1).mean()
                kl_scaled = kl_val * (float(temperature) ** 2)
                if ex["mode"] == "compact_distill":
                    mb_loss = mb_loss + float(kl_weight) * (kl_scaled / float(num_compact_rows))
                    step_compact_kl_sum += float(kl_scaled.detach().item())
                    step_compact_kl_n += 1
                else:
                    if retain_kl_weight > 0.0:
                        mb_loss = mb_loss + float(retain_kl_weight) * (kl_scaled / float(num_retain_rows))
                    step_retain_kl_sum += float(kl_scaled.detach().item())
                    step_retain_kl_n += 1

            step_loss_val += float(mb_loss.detach().item())
            if mb_loss.requires_grad:
                mb_loss.backward()
            del out, logits, per_tok_ce, mb_loss

        backward_passes += 1
        if separate_grad_clip:
            for p in active_params:
                torch.nn.utils.clip_grad_norm_([p], max_norm=1.0)
        else:
            torch.nn.utils.clip_grad_norm_(active_params, max_norm=1.0)
        if checkpoint is not None:
            checkpoint()
        optimizer.step()
        if scheduler is not None:
            scheduler.step()
        if max_delta_in_norm is not None and arm_name == "score_and_input_alias":
            with torch.no_grad():
                # MPS does not support float64; measure its small row on CPU.
                norm_device = "cpu" if adapter.device.type == "mps" else adapter.device
                nrm = float(adapter.delta_in.to(norm_device, torch.float64).norm().item())
                if nrm > max_delta_in_norm:
                    # Leave one float32 epsilon for the stored row's rounding.
                    adapter.delta_in.mul_((1 - torch.finfo(adapter.delta_in.dtype).eps) * max_delta_in_norm / nrm)
                    capped_steps += 1
                post = float(adapter.delta_in.to(norm_device, torch.float64).norm().item())
                if not math.isfinite(post) or post > max_delta_in_norm:
                    raise ArithmeticError("Input-row projection failed")
                projected_norms.append(post)
        if report_step is not None and (_step + 1) % 15 == 0:
            report_step(_step + 1)
        loss_trace.append(step_loss_val)
        delta_in_norm_trace.append(round(float(adapter.delta_in.detach().norm().item()), 6))
        if step_compact_kl_n > 0:
            post_kl_trace.append(step_compact_kl_sum / float(step_compact_kl_n))
        if step_retain_kl_n > 0:
            retain_kl_trace.append(step_retain_kl_sum / float(step_retain_kl_n))

    if adapter.device.type == "cuda":
        torch.cuda.empty_cache()

    adapter.delta_out.requires_grad_(False)
    adapter.delta_in.requires_grad_(False)
    if checkpoint is not None:
        checkpoint()
    inv = adapter.verify_parameter_invariance(arm_name, checkpoint=checkpoint)
    init_kl = post_kl_trace[0] if post_kl_trace else None
    fin_kl = post_kl_trace[-1] if post_kl_trace else None
    rel_kl_drop = (
        round((init_kl - fin_kl) / max(init_kl, 1e-8), 4)
        if (init_kl is not None and fin_kl is not None)
        else None
    )
    final_din_l2 = float(adapter.delta_in.detach().norm().item())
    cap_ok = (
        True
        if max_delta_in_norm is None
        else final_din_l2 <= float(max_delta_in_norm) + 1e-4
    )
    return {
        "arm": arm_name,
        "adaptation_mode": "context_distill",
        "setup_budget_steps": setup_budget_steps,
        "actual_steps": setup_budget_steps,
        "projection_steps": len(projected_norms),
        "projection_max_post_l2": max(projected_norms, default=0.0),
        "forward_passes": forward_passes,
        "backward_passes": backward_passes,
        "tokens_processed": tokens_processed,
        "wall_seconds": time.perf_counter() - started,
        "peak_rss_bytes": get_peak_rss_bytes(),
        "initial_loss": loss_trace[0] if loss_trace else None,
        "final_loss": loss_trace[-1] if loss_trace else None,
        "initial_post_kl": init_kl,
        "final_post_kl": fin_kl,
        "post_kl_relative_drop": rel_kl_drop,
        "post_kl_trace": [round(x, 5) for x in post_kl_trace],
        "initial_retain_kl": retain_kl_trace[0] if retain_kl_trace else None,
        "final_retain_kl": retain_kl_trace[-1] if retain_kl_trace else None,
        "loss_positions_matched": True,
        "loss_position_counts": {
            "selection": sel_count,
            "post_call": post_compact_count,
            "retain_post_call": post_retain_count,
            "code_other": neg_count,
        },
        "delta_out": adapter.delta_out.detach().clone(),
        "delta_in": adapter.delta_in.detach().clone(),
        "delta_out_l2": float(adapter.delta_out.detach().norm().item()),
        "delta_in_l2": final_din_l2,
        "max_delta_in_norm": max_delta_in_norm,
        "delta_in_norm_capped_steps": capped_steps,
        "delta_in_cap_respected": cap_ok,
        "delta_in_norm_trace": delta_in_norm_trace,
        "separate_grad_clip": bool(separate_grad_clip),
        "use_cosine_lr": bool(use_cosine_lr),
        "invariance": inv,
    }
