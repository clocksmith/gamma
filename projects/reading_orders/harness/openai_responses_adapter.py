"""Bounded live OpenAI Responses API adapter pinned to gpt-5.2-2025-12-11.

Uses Python standard library (`urllib.request`) only — zero external deps.
Enforces:
- Exact pinned snapshot `gpt-5.2-2025-12-11` with fail-closed response verification
  (`ModelRevisionMismatchError` on missing or mismatched response `model`).
- Stateless independent calls (`store: False`, NO `tools`, NO `previous_response_id`),
  `reasoning: {"effort": "none"}`, `temperature: 0`, and server-side `max_output_tokens`.
- Accurate OpenAI Responses usage settlement:
  - `usage.output_tokens` ALREADY includes `usage.output_tokens_details.reasoning_tokens`
    (billed once at $14.00/1M; `reasoning_tokens` logged for telemetry only).
  - `usage.input_tokens` ALREADY includes `usage.input_tokens_details.cached_tokens`
    (`uncached_input = max(0, input_tokens - cached_tokens)` billed at $1.75/1M,
    `cached_tokens` billed at $0.175/1M).
- Unknown-billing timeouts raise `UnknownBillingTimeoutError` (never retried;
  pre-dispatch worst-case reservation stays permanently committed).
"""

from __future__ import annotations

import json
import os
import re
import socket
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

from .passages import format_passages
from .patterns import (
    ModelCallRequest,
    ModelCallResponse,
    ModelRevisionMismatchError,
    UnknownBillingTimeoutError,
)

DEFAULT_OPENAI_ENDPOINT = "https://api.openai.com/v1/responses"
PINNED_GPT52_SNAPSHOT = "gpt-5.2-2025-12-11"
DEFAULT_OPENAI_KEY_FILE = Path("/Users/xyz/.config/deco/keys/openai")

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)


def resolve_openai_api_key(
    api_key: Optional[str] = None,
    key_file: Path = DEFAULT_OPENAI_KEY_FILE,
) -> str:
    """Resolve OpenAI API key from explicit arg, OPENAI_API_KEY env, or key_file.

    Never reads SSH keys and never prints or logs the resolved secret.
    """
    if api_key and api_key.strip():
        return api_key.strip()
    env_val = os.environ.get("OPENAI_API_KEY", "").strip()
    if env_val:
        return env_val
    if key_file.is_file():
        for line in key_file.read_text(encoding="utf-8").splitlines():
            candidate = line.strip()
            if candidate and not candidate.startswith("#"):
                return candidate
    raise RuntimeError(
        "OpenAI API key not found in OPENAI_API_KEY or configured key file."
    )


def build_prompt_for_request(request: ModelCallRequest) -> str:
    """Serialize a ModelCallRequest into a deterministic JSON-response prompt."""
    sections: List[str] = [
        f"ROLE: {request.role}",
        f"PATTERN: {request.pattern} | STEP: {request.step}",
        f"INSTRUCTIONS:\n{request.instructions}",
    ]
    if request.passages_loaded:
        sections.append("PASSAGES:\n" + format_passages(request.passages_loaded))
    if request.ledger is not None:
        sections.append("CURRENT LEDGER:\n" + request.ledger.to_prompt_json())
    if request.questions is not None:
        sections.append("QUESTIONS:\n" + json.dumps(request.questions, indent=2, sort_keys=True))
    sections.append(
        "RESPONSE FORMAT: Return ONLY a single valid JSON object with keys "
        "`ledger_update` (object with `claims`, `revisions`, `no_change`), "
        "`rewind_request` (list of earlier span IDs, empty unless requesting rewind), "
        "`rewind_reason` (string), and `answers` (object mapping decision_id to "
        "`{\"reading\": ..., \"cited_spans\": [...]}`)."
    )
    return "\n\n".join(sections)


def _extract_response_text(resp_json: Dict[str, Any]) -> str:
    """Extract output text from an OpenAI Responses API JSON payload."""
    direct = resp_json.get("output_text")
    if isinstance(direct, str) and direct.strip():
        return direct
    output_items = resp_json.get("output")
    if isinstance(output_items, list):
        parts: List[str] = []
        for item in output_items:
            if not isinstance(item, dict):
                continue
            content = item.get("content")
            if isinstance(content, list):
                for block in content:
                    if isinstance(block, dict) and isinstance(block.get("text"), str):
                        parts.append(block["text"])
            elif isinstance(item.get("text"), str):
                parts.append(item["text"])
        if parts:
            return "\n".join(parts)
    return ""


def _extract_json_payload(text: str) -> Dict[str, Any]:
    """Extract a JSON object from raw model text (fenced or plain)."""
    stripped = (text or "").strip()
    if not stripped:
        return {}
    fence = _JSON_FENCE_RE.search(stripped)
    candidate = fence.group(1) if fence else stripped
    try:
        parsed = json.loads(candidate)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        start = candidate.find("{")
        end = candidate.rfind("}")
        if start != -1 and end > start:
            try:
                parsed = json.loads(candidate[start : end + 1])
                return parsed if isinstance(parsed, dict) else {}
            except json.JSONDecodeError:
                return {}
        return {}


def _nonneg_int(value: Any) -> int:
    try:
        iv = int(value)
        return iv if iv >= 0 else 0
    except (TypeError, ValueError):
        return 0


def _is_timeout_error(exc: BaseException) -> bool:
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return True
    if isinstance(exc, urllib.error.URLError):
        reason = getattr(exc, "reason", None)
        if isinstance(reason, (TimeoutError, socket.timeout)):
            return True
        if "timed out" in str(reason).lower():
            return True
    return "timed out" in str(exc).lower()


class OpenAIResponsesAdapter:
    """Stateless, pinned OpenAI Responses API adapter (`gpt-5.2-2025-12-11`)."""

    def __init__(
        self,
        model_id: str = PINNED_GPT52_SNAPSHOT,
        max_output_tokens: int = 1024,
        timeout_secs: float = 60.0,
        endpoint_url: str = DEFAULT_OPENAI_ENDPOINT,
        api_key: Optional[str] = None,
        key_file: Path = DEFAULT_OPENAI_KEY_FILE,
    ) -> None:
        self.model_id = model_id
        self.model_revision = model_id
        self.max_output_tokens = int(max_output_tokens)
        # OpenAI's max_output_tokens already includes reasoning tokens;
        # keep max_thinking_tokens=0 so pre-call reservation never double-counts.
        self.max_thinking_tokens = 0
        self.timeout_secs = float(timeout_secs)
        self.endpoint_url = endpoint_url
        self._explicit_api_key = api_key
        self._key_file = key_file
        self._call_count = 0

    @property
    def call_count(self) -> int:
        return self._call_count

    def build_payload(self, request: ModelCallRequest) -> Dict[str, Any]:
        """Build the exact stateless OpenAI Responses API JSON request body."""
        return {
            "model": self.model_id,
            "reasoning": {"effort": "none"},
            "temperature": 0,
            "max_output_tokens": self.max_output_tokens,
            "store": False,
            "input": build_prompt_for_request(request),
        }

    def call(self, request: ModelCallRequest) -> ModelCallResponse:
        """Dispatch one stateless POST to /v1/responses and verify pinned snapshot."""
        self._call_count += 1
        secret_key = resolve_openai_api_key(self._explicit_api_key, self._key_file)
        payload = self.build_payload(request)
        body = json.dumps(payload).encode("utf-8")

        http_req = urllib.request.Request(
            url=self.endpoint_url,
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {secret_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )

        try:
            with urllib.request.urlopen(http_req, timeout=self.timeout_secs) as resp:
                raw_bytes = resp.read()
        except Exception as exc:
            if _is_timeout_error(exc):
                raise UnknownBillingTimeoutError(
                    f"OpenAI Responses request timed out after {self.timeout_secs}s "
                    "(billing unknown; do not retry)."
                ) from exc
            if isinstance(exc, urllib.error.HTTPError):
                err_body = ""
                try:
                    err_body = exc.read().decode("utf-8", errors="replace")[:400]
                except Exception:
                    pass
                raise RuntimeError(
                    f"OpenAI Responses HTTP {exc.code}: {err_body}"
                ) from exc
            raise RuntimeError(f"OpenAI Responses request failed: {exc}") from exc

        resp_json = json.loads(raw_bytes.decode("utf-8"))
        if not isinstance(resp_json, dict):
            raise RuntimeError("OpenAI Responses returned non-object JSON payload")

        # Fail-closed pinned snapshot verification.
        returned_model = resp_json.get("model")
        if returned_model != self.model_id:
            raise ModelRevisionMismatchError(
                f"Expected pinned model snapshot {self.model_id!r}, "
                f"but API returned {returned_model!r}"
            )
        self.model_revision = str(returned_model)

        # Usage settlement without double-counting cached_tokens or reasoning_tokens.
        usage = resp_json.get("usage") if isinstance(resp_json.get("usage"), dict) else {}
        total_input = _nonneg_int(usage.get("input_tokens"))
        in_details = (
            usage.get("input_tokens_details")
            if isinstance(usage.get("input_tokens_details"), dict)
            else {}
        )
        cached_tokens = _nonneg_int(in_details.get("cached_tokens"))
        uncached_input = max(0, total_input - cached_tokens)

        output_tokens = _nonneg_int(usage.get("output_tokens"))
        out_details = (
            usage.get("output_tokens_details")
            if isinstance(usage.get("output_tokens_details"), dict)
            else {}
        )
        reasoning_tokens = _nonneg_int(out_details.get("reasoning_tokens"))

        raw_text = _extract_response_text(resp_json)
        parsed = _extract_json_payload(raw_text)

        return ModelCallResponse(
            ledger_update=parsed.get("ledger_update", {}) if isinstance(parsed.get("ledger_update"), dict) else {},
            rewind_request=[str(s) for s in parsed.get("rewind_request", [])] if isinstance(parsed.get("rewind_request"), list) else [],
            rewind_reason=str(parsed.get("rewind_reason", "")),
            answers=parsed.get("answers", {}) if isinstance(parsed.get("answers"), dict) else {},
            input_tokens=uncached_input,
            output_tokens=output_tokens,
            thinking_tokens=reasoning_tokens,  # telemetry only; already included in output_tokens
            cache_read_tokens=cached_tokens,
            searches_used=0,
            raw_text=raw_text,
        )
