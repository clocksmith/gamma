"""Public paired counts for the two frozen follow-up application rules."""

from bound_report import analyze
from by_domain import assignment
from delimit_report import panel
from desks import DESKS, key
from pointer_report import audit
from recount import RAW, read


def comparison():
    lookup = read(RAW / "lookup.json")["items"]
    offices, _ = panel()
    _, choices = assignment("potential01")
    ordinary = {k for k, r in lookup.items() if r["repair"]["near"]["domain"][2]}
    selected = set()
    for d, (mode, slot) in zip(DESKS, choices, strict=True):
        which = ("action", "domain", "fallback")[slot // 4]
        selected.update(
            k
            for k, r in lookup.items()
            if offices[k] == d and r["repair"][mode][which][slot % 4]
        )
    assert len(ordinary) == 74 and len(selected) == 76
    assert key(sorted(selected)) == read(RAW / "potential01.domain.json")["exact"]
    return ordinary, selected


def recount():
    _, _, records = analyze("bound01")
    for k in ("stages", "regular"):
        records[k] = audit(k + "01")[1]
    rows = read(RAW / "application.json")
    expect = [
        (k, t)
        for k in ("stages", "regular", "earlier", "turn")
        for t in ((6, 11) if k in ("earlier", "turn") else (11, 6))
    ]
    assert [(r["mode"], r["rule"]) for r in rows] == expect
    assert len({r["digest"] for r in rows}) == len(rows)
    sizes = {}
    for i, r in enumerate(rows):
        k, tag = expect[i]
        a = records[k]
        items = a["items"]
        ids = {x["case"] for x in items}
        before = {x["case"] for x in items if x["exact"]}
        right = {x["case"] for x in items if x["action"]}
        fields, after = set(r["fields"]), set(r["exact"])
        assert fields <= ids and after == (right & fields)
        assert len(fields) == len(r["fields"]) and len(after) == len(r["exact"])
        assert all(len(bytes.fromhex(r[s])) == 32 for s in ("calls", "digest"))
        size = r["size"]
        assert sizes.setdefault(k, size) == size
        if k in ("earlier", "turn"):
            assert size == 15968
        else:
            assert size > 2838
        yield k, tag, size, before, after, len(fields), min(a["facts"]), i % 2 == 0


def table():
    assert __debug__
    rivals, chosen = comparison()
    print("# Checking the same phrases on four new programs\n")
    print(
        "| Mode | Rule | Primary | Bytes | Before | Fields | Complete | Fixes | Breaks | +/− vs 74 | +/− vs 76 | Facts |"
    )
    print("|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for k, tag, n, before, after, fields, keep, primary in recount():

        def versus(other):
            return f"{len(after - other)}/{len(other - after)}"

        print(
            "|",
            " | ".join(
                map(
                    str,
                    [
                        k,
                        tag,
                        "yes" if primary else "no",
                        n,
                        len(before),
                        fields,
                        len(after),
                        len(after - before),
                        len(before - after),
                        versus(rivals),
                        versus(chosen),
                        keep,
                    ],
                )
            ),
            "|",
        )
    print(
        "\nAll calls use the original 128 open requests. A check leaves the predicted action unchanged. "
        "Fixes and breaks compare to the same generation before application checks. "
        "Facts are inherited from the corresponding generation, out of 15. "
        "Only files at or below 16,384 bytes with all 15 facts can qualify."
    )


if __name__ == "__main__":
    table()
