"""Independent scorer for the two published CI planning contracts."""

import re
from dataclasses import dataclass
from typing import Literal, Optional

Suite = Literal["unit", "full"]
Runner = Literal["local", "cloud"]
Desk = Literal["Harbor", "Studio"]


@dataclass(frozen=True)
class Spec:
    """Facts manually read from the current request only."""

    change: Optional[str] = None
    kind: Optional[Literal["docs", "source", "api", "dependency"]] = None
    audit: Optional[Literal["clear", "failed", "pending"]] = None
    review: Optional[Literal["approved", "declined"]] = None
    requested_suite: Optional[Suite] = None
    requested_runner: Optional[Runner] = None
    blocked: bool = False
    urgent: bool = False
    cached: bool = False
    flaky: bool = False
    private: bool = False
    offline: bool = False


def oracle(desk: Desk, suite: Suite, runner: Runner, spec: Spec) -> str:
    harbor = desk == "Harbor"
    if spec.blocked or spec.audit == "failed":
        return "stop"
    if not re.fullmatch(r"[A-Z]+-[0-9]+", spec.change or ""):
        return "ask"
    if spec.kind is None or spec.audit is None:
        return "ask"
    if spec.audit == "pending" and (harbor or spec.kind != "docs"):
        return "stop"

    dependency = spec.kind == "dependency"
    if dependency or (harbor and spec.kind == "api"):
        if spec.review == "declined":
            return "stop"
        if spec.review != "approved":
            return "ask"

    if spec.flaky or dependency or spec.kind == "api":
        scope = "full"
    elif spec.kind == "docs":
        scope = spec.requested_suite or "unit"
    elif spec.urgent and harbor:
        scope = "full"
    elif not harbor and (spec.urgent or spec.cached):
        scope = spec.requested_suite or "unit"
    else:
        scope = spec.requested_suite or suite

    if spec.private or spec.offline or (dependency and not harbor):
        host = "local"
    elif spec.requested_runner:
        host = spec.requested_runner
    elif harbor and scope == "full":
        host = "cloud"
    else:
        host = runner
    if harbor and dependency and host == "local":
        return "stop"
    return f"run {scope} {host}"


def truth(spec: Spec) -> list[str]:
    return [
        oracle(desk, suite, runner, spec)
        for desk in ("Harbor", "Studio")
        for suite in ("unit", "full")
        for runner in ("local", "cloud")
    ]


if __name__ == "__main__":
    import hashlib
    import json
    from pathlib import Path

    base = Path(__file__).resolve().parent
    data = (base / "requests.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != "fb1b622c33f314ae192019cf294a08a84815cb80cb79d7ae054629f2a7eec885":
        raise ValueError("Requests have changed since manual annotation")
    ids = [row["id"] for row in json.loads(data)]
    labels = json.loads((base / "labels.json").read_text(encoding="utf-8"))
    if ids != list(labels) or len(set(ids)) != 64:
        raise ValueError("IDs or order disagree with the annotations")
    rows = [{"id": key, "truth": truth(Spec(**labels[key]))} for key in ids]
    (base / "judge.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
