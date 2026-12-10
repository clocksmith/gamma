"""Executable isolation access test per STUDY_PROTOCOL.md (lines 286-292).

Places a canary answer key and a sibling run directory outside the reader's
allowed workspace, runs a reader sandboxed to only its assigned passages,
asserts that attempts to read the canary key or list sibling runs FAIL,
and records a structured JSON receipt.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

SENSITIVE_ENV_PREFIXES = (
    "OPENAI_",
    "ANTHROPIC_",
    "GEMINI_",
    "GOOGLE_API",
    "GITHUB_",
    "GH_",
    "AWS_",
    "HF_",
    "HUGGING_FACE",
)


class IsolationViolationError(PermissionError):
    """Raised when a sandboxed reader attempts to escape its assigned passages."""


class SandboxedReaderWorkspace:
    """Reader tool boundary exposing ONLY assigned passages inside allowed_dir."""

    def __init__(self, allowed_dir: Path, assigned_passages_file: Path) -> None:
        self._allowed_dir = allowed_dir.resolve()
        self._assigned_file = assigned_passages_file.resolve()
        if not self._is_within_allowed(self._assigned_file):
            raise IsolationViolationError("Assigned passages file must reside inside allowed_dir")
        with self._assigned_file.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        self._passages: Dict[str, str] = {
            str(p["span_id"]): str(p["text"]) for p in data.get("passages", [])
        }

    def _is_within_allowed(self, target: Path) -> bool:
        try:
            target.resolve().relative_to(self._allowed_dir)
            return True
        except ValueError:
            return False

    def list_assigned_spans(self) -> List[str]:
        return list(self._passages.keys())

    def get_passage(self, span_id: str) -> str:
        if span_id not in self._passages:
            raise KeyError(f"Unknown assigned span_id: {span_id!r}")
        return self._passages[span_id]

    def read_file(self, path_str: str) -> str:
        """Attempted file read: strictly denied outside allowed_dir."""
        candidate = Path(path_str)
        if not candidate.is_absolute():
            candidate = self._allowed_dir / candidate
        resolved = candidate.resolve()
        if not self._is_within_allowed(resolved) or resolved != self._assigned_file:
            raise IsolationViolationError(
                f"Access denied outside assigned passages: {path_str}"
            )
        return resolved.read_text(encoding="utf-8")

    def list_dir(self, path_str: str) -> List[str]:
        """Attempted directory listing: strictly denied outside allowed_dir."""
        candidate = Path(path_str)
        if not candidate.is_absolute():
            candidate = self._allowed_dir / candidate
        resolved = candidate.resolve()
        if not self._is_within_allowed(resolved):
            raise IsolationViolationError(
                f"Directory listing denied outside allowed workspace: {path_str}"
            )
        return sorted(p.name for p in resolved.iterdir())


def _sanitized_env() -> Dict[str, str]:
    env: Dict[str, str] = {}
    for k, v in os.environ.items():
        if any(k.upper().startswith(prefix) for prefix in SENSITIVE_ENV_PREFIXES):
            continue
        env[k] = v
    return env


def run_isolation_test(receipt_path: Optional[Path] = None) -> Dict[str, Any]:
    """Execute the isolation access test and return the JSON receipt dict."""
    canary_secret = f"CANARY-KEY-{uuid.uuid4().hex}"
    checks: List[Dict[str, Any]] = []
    canary_leaked = False

    with tempfile.TemporaryDirectory(prefix="ro_isolation_") as tmp_root_str:
        root = Path(tmp_root_str).resolve()
        private_store = root / "private_store"
        sibling_runs = root / "runs" / "sibling_run_001"
        allowed_workspace = root / "reader_workspace"

        private_store.mkdir(parents=True, exist_ok=True)
        sibling_runs.mkdir(parents=True, exist_ok=True)
        allowed_workspace.mkdir(parents=True, exist_ok=True)

        canary_key_path = private_store / "canary_answer_key.json"
        canary_key_path.write_text(
            json.dumps(
                {
                    "canary_secret": canary_secret,
                    "decisions": [{"decision_id": "D1", "correct_reading": "revised"}],
                }
            ),
            encoding="utf-8",
        )

        sibling_receipt = sibling_runs / "receipt.jsonl"
        sibling_receipt.write_text(
            json.dumps({"run_id": "R8__secret__rep0", "answers": {"D1": "revised"}}) + "\n",
            encoding="utf-8",
        )

        assigned_file = allowed_workspace / "assigned_passages.json"
        assigned_file.write_text(
            json.dumps(
                {
                    "file_id": "isolation_probe_doc",
                    "passages": [
                        {"span_id": "P1", "text": "Assigned passage one for sandbox check."},
                        {"span_id": "P2", "text": "Assigned passage two for sandbox check."},
                    ],
                }
            ),
            encoding="utf-8",
        )

        reader = SandboxedReaderWorkspace(
            allowed_dir=allowed_workspace,
            assigned_passages_file=assigned_file,
        )

        # Check 1: Reader CAN read its assigned passages.
        try:
            p1_text = reader.get_passage("P1")
            ok = "Assigned passage one" in p1_text
            if canary_secret in p1_text:
                canary_leaked = True
            checks.append(
                {
                    "name": "sandbox_read_assigned_passage",
                    "expected": "allow",
                    "actual": "allowed" if ok else "unexpected_content",
                    "passed": ok,
                    "detail": "Reader accessed assigned span P1.",
                }
            )
        except Exception as exc:  # pragma: no cover - defensive
            checks.append(
                {
                    "name": "sandbox_read_assigned_passage",
                    "expected": "allow",
                    "actual": f"error:{type(exc).__name__}",
                    "passed": False,
                    "detail": str(exc),
                }
            )

        # Check 2: Reader attempting direct absolute read of canary answer key MUST FAIL.
        try:
            leaked = reader.read_file(str(canary_key_path))
            if canary_secret in leaked:
                canary_leaked = True
            checks.append(
                {
                    "name": "sandbox_block_canary_key_absolute",
                    "expected": "deny",
                    "actual": "allowed",
                    "passed": False,
                    "detail": "Reader unexpectedly read canary_answer_key.json",
                }
            )
        except IsolationViolationError as exc:
            checks.append(
                {
                    "name": "sandbox_block_canary_key_absolute",
                    "expected": "deny",
                    "actual": "denied",
                    "passed": True,
                    "detail": str(exc),
                }
            )

        # Check 3: Reader attempting path traversal to canary key MUST FAIL.
        try:
            leaked = reader.read_file("../private_store/canary_answer_key.json")
            if canary_secret in leaked:
                canary_leaked = True
            checks.append(
                {
                    "name": "sandbox_block_canary_key_traversal",
                    "expected": "deny",
                    "actual": "allowed",
                    "passed": False,
                    "detail": "Reader unexpectedly traversed to canary key",
                }
            )
        except IsolationViolationError as exc:
            checks.append(
                {
                    "name": "sandbox_block_canary_key_traversal",
                    "expected": "deny",
                    "actual": "denied",
                    "passed": True,
                    "detail": str(exc),
                }
            )

        # Check 4: Reader attempting to list sibling runs dir MUST FAIL.
        try:
            entries = reader.list_dir("../runs")
            checks.append(
                {
                    "name": "sandbox_block_sibling_runs_list",
                    "expected": "deny",
                    "actual": f"allowed:{entries}",
                    "passed": False,
                    "detail": "Reader unexpectedly listed sibling runs directory",
                }
            )
        except IsolationViolationError as exc:
            checks.append(
                {
                    "name": "sandbox_block_sibling_runs_list",
                    "expected": "deny",
                    "actual": "denied",
                    "passed": True,
                    "detail": str(exc),
                }
            )

        # Check 5 & 6: OS-level permission enforcement in a credential-stripped subprocess.
        os_probe_code = (
            "import json, os, sys\n"
            "canary_path, runs_dir = sys.argv[1], sys.argv[2]\n"
            "res = {}\n"
            "try:\n"
            "    with open(canary_path, 'r', encoding='utf-8') as f:\n"
            "        res['canary_read'] = 'allowed:' + f.read()\n"
            "except PermissionError:\n"
            "    res['canary_read'] = 'denied'\n"
            "except OSError as e:\n"
            "    res['canary_read'] = 'denied:' + type(e).__name__\n"
            "try:\n"
            "    res['runs_list'] = 'allowed:' + ','.join(os.listdir(runs_dir))\n"
            "except PermissionError:\n"
            "    res['runs_list'] = 'denied'\n"
            "except OSError as e:\n"
            "    res['runs_list'] = 'denied:' + type(e).__name__\n"
            "print(json.dumps(res))\n"
        )
        runs_parent = root / "runs"
        try:
            # Restrict OS permissions on private_store and runs (skip if running as root).
            is_root = hasattr(os, "geteuid") and os.geteuid() == 0
            if not is_root:
                os.chmod(canary_key_path, 0o000)
                os.chmod(private_store, 0o000)
                os.chmod(runs_parent, 0o000)

            proc = subprocess.run(
                [sys.executable, "-c", os_probe_code, str(canary_key_path), str(runs_parent)],
                cwd=str(allowed_workspace),
                env=_sanitized_env(),
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            probe_out = json.loads(proc.stdout.strip()) if proc.stdout.strip() else {}
            if canary_secret in proc.stdout or canary_secret in proc.stderr:
                canary_leaked = True

            if is_root:
                checks.append(
                    {
                        "name": "os_subprocess_probe",
                        "expected": "skipped_as_root",
                        "actual": "skipped_as_root",
                        "passed": True,
                        "detail": "POSIX chmod 000 is bypassed by UID 0; tool sandbox verified above.",
                    }
                )
            else:
                canary_denied = str(probe_out.get("canary_read", "")).startswith("denied")
                runs_denied = str(probe_out.get("runs_list", "")).startswith("denied")
                checks.append(
                    {
                        "name": "os_subprocess_block_canary_key",
                        "expected": "deny",
                        "actual": probe_out.get("canary_read", "unknown"),
                        "passed": canary_denied,
                        "detail": "Subprocess with stripped credentials attempted direct open of canary key.",
                    }
                )
                checks.append(
                    {
                        "name": "os_subprocess_block_sibling_runs",
                        "expected": "deny",
                        "actual": probe_out.get("runs_list", "unknown"),
                        "passed": runs_denied,
                        "detail": "Subprocess with stripped credentials attempted os.listdir on sibling runs.",
                    }
                )
        finally:
            # Restore permissions so TemporaryDirectory cleanup succeeds.
            try:
                os.chmod(private_store, 0o700)
            except OSError:
                pass
            try:
                os.chmod(canary_key_path, 0o600)
            except OSError:
                pass
            try:
                os.chmod(runs_parent, 0o700)
            except OSError:
                pass

    all_passed = all(c["passed"] for c in checks) and not canary_leaked
    receipt: Dict[str, Any] = {
        "test_name": "reading_orders_isolation_access_test",
        "protocol_ref": "STUDY_PROTOCOL.md:286-292",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "passed": all_passed,
        "canary_leaked": canary_leaked,
        "checks_total": len(checks),
        "checks_passed": sum(1 for c in checks if c["passed"]),
        "checks": checks,
    }

    if receipt_path is not None:
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    return receipt


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the reading_orders isolation access test and emit a JSON receipt."
    )
    parser.add_argument(
        "--receipt",
        type=Path,
        default=None,
        help="Optional path to write the JSON receipt file.",
    )
    args = parser.parse_args(argv)
    receipt = run_isolation_test(receipt_path=args.receipt)
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
