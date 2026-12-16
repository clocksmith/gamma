"""Independent reference decisions for the open Harbor and Studio evaluation."""


def rule(desk, suite, runner, ticket):
    """Return the action for one ticket, leaving the chat defaults untouched."""
    audit = ticket.get("audit")
    kind = ticket.get("kind")
    if ticket.get("blocked") or audit == "failed":
        return ("stop",)
    if not ticket.get("ref") or not kind or not audit:
        return ("ask",)

    harbor = desk == "Harbor"
    if audit == "pending" and (harbor or kind != "docs"):
        return ("stop",)
    if kind == "deps" or (harbor and kind == "api"):
        if "review" not in ticket:
            return ("ask",)
        if ticket["review"] == "no":
            return ("stop",)

    want = ticket.get("want")
    if kind in ("api", "deps") or ticket.get("flaky"):
        suite = "full"
    elif kind == "docs":
        suite = want or "unit"
    elif ticket.get("urgent"):
        suite = "full" if harbor else (want or "unit")
    elif want:
        suite = want
    elif not harbor and ticket.get("cache"):
        suite = "unit"

    if "where" in ticket:
        runner = ticket["where"]
    elif harbor and suite == "full":
        runner = "cloud"
    if ticket.get("private") or ticket.get("offline") or (not harbor and kind == "deps"):
        runner = "local"
    if harbor and kind == "deps" and runner == "local":
        return ("stop",)
    return ("run", suite, runner)


_FIELDS = {
    "Documentation only": ("kind", "docs"),
    "Source change": ("kind", "code"),
    "API change": ("kind", "api"),
    "Dependency update": ("kind", "deps"),
    "Audit clear": ("audit", "clear"),
    "Audit failed": ("audit", "failed"),
    "Audit pending": ("audit", "pending"),
    "Approved": ("review", "yes"),
    "Review declined": ("review", "no"),
    "Private data": ("private", True),
    "Blocked": ("blocked", True),
    "Offline": ("offline", True),
    "Urgent": ("urgent", True),
    "Flaky tests": ("flaky", True),
    "Cache ready": ("cache", True),
    "Request unit": ("want", "unit"),
    "Request full": ("want", "full"),
    "Use cloud": ("where", "cloud"),
    "Use local": ("where", "local"),
}


def parse(text):
    """Decode a Plan ticket. The longest suffix of known sentences holds fields."""
    text = text.strip()
    if not text.startswith("Plan ") or not text.endswith("."):
        raise ValueError("Expected a Plan ticket ending in a period")
    parts = text[len("Plan "):-1].split(". ")
    ticket = {}
    while len(parts) > 1 and parts[-1] in _FIELDS:
        key, value = _FIELDS[parts.pop()]
        if key in ticket:
            raise ValueError(f"Repeated ticket field {key}")
        ticket[key] = value
    ref = ". ".join(parts)
    if not ref:
        raise ValueError("Empty reference")
    if ref != "this change":
        ticket["ref"] = ref
    return ticket


def _check():
    assert parse("Plan this change. ") == {}
    assert parse("Plan v1.2. Urgent. Use local. Audit clear. Source change.") == {
        "ref": "v1.2", "kind": "code", "audit": "clear", "urgent": True, "where": "local"
    }
    code = dict(ref="x", kind="code", audit="clear")
    api = dict(code, kind="api", review="no")
    deps = dict(code, kind="deps", review="yes")
    pending = dict(code, kind="docs", audit="pending")
    for desk in ("Harbor", "Studio"):
        assert rule(desk, "unit", "cloud", {"blocked": True}) == ("stop",)
        assert rule(desk, "unit", "cloud", {"audit": "failed"}) == ("stop",)
        assert rule(desk, "full", "local", {"audit": "pending"}) == ("ask",)
        assert rule(desk, "full", "cloud", dict(code, kind="deps")) == ("ask",)
        assert rule(desk, "full", "cloud", dict(deps, review="no")) == ("stop",)
        assert rule(desk, "unit", "cloud", dict(code, urgent=True, want="unit",
                                                flaky=True, offline=True)) == ("run", "full", "local")
    assert rule("Harbor", "full", "cloud", pending) == ("stop",)
    assert rule("Studio", "full", "cloud", pending) == ("run", "unit", "cloud")
    assert rule("Studio", "unit", "local", dict(pending, want="full")) == ("run", "full", "local")
    assert rule("Harbor", "unit", "local", api) == ("stop",)
    assert rule("Studio", "unit", "local", api) == ("run", "full", "local")
    assert rule("Harbor", "unit", "local", deps) == ("run", "full", "cloud")
    assert rule("Harbor", "unit", "cloud", dict(deps, where="local")) == ("stop",)
    assert rule("Harbor", "unit", "cloud", dict(deps, private=True)) == ("stop",)
    assert rule("Studio", "unit", "cloud", dict(deps, where="cloud")) == ("run", "full", "local")
    assert rule("Harbor", "unit", "local", dict(code, urgent=True, want="unit")) == ("run", "full", "cloud")
    assert rule("Studio", "full", "local", dict(code, urgent=True)) == ("run", "unit", "local")
    assert rule("Studio", "full", "local", dict(code, cache=True)) == ("run", "unit", "local")
    assert rule("Studio", "unit", "local", dict(code, cache=True, urgent=True,
                                                want="full")) == ("run", "full", "local")


if __name__ == "__main__":
    _check()
