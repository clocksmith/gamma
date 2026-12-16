"""One offline view of current tests against the project gates. All inputs are public receipts."""

import sys

from delimit_report import panel
from desk_pairs import outcomes
from desk_report import verified
from by_domain import assignment
from desks import DESKS, key
from recount import RAW, base, logits, read
from trials_report import grades


def assemble(extras):
    d, components = panel()
    modes = {}

    def add(k, name, done, keep, kind, doc):
        assert k not in modes and done <= d.keys() and 0 <= keep <= 15
        modes[k] = (name, done, keep, kind, doc)

    def trial(k, name, value, kind, doc):
        rows = value["items"]
        assert len(rows) == 128 and {q["case"] for q in rows} == d.keys()
        pair = tuple({x["case"] for x in rows if x[q]} for q in ("action", "fields"))
        assert k not in components
        keep = min(value["facts"])
        if keep == 15:
            components[k] = pair
        add(k, name, set.intersection(*pair), keep, kind, doc)

    add("old", "Original edit", set.intersection(*components["calls01"]), 15, "attention", "CALLS")
    usual = grades("usual01")[1]
    for k, name in [
        ("catalog", "Catalog"),
        ("atlas", "One example per action"),
        ("near", "Four retrieved examples"),
        ("shared", "Edit with grammar"),
    ]:
        trial("grammar-" + k, name, usual[k], "attention" if k == "shared" else "ordinary", "USUAL")
    group = grades("terminal01")[1]
    for k, title in [
        ("plain", "Fixed output edit"),
        ("values", "Fixed, extra copy weight"),
        ("context", "Stage-specific output edit"),
        ("focused", "Stage-specific, extra copy weight"),
    ]:
        trial("end-" + k, title, group[k], "terminal", "TERMINAL")
    repairs = read(RAW / "lookup.json")["items"]
    assert repairs.keys() == d.keys()
    for k in ("near", "shared", "catalog", "atlas"):
        options = [
            {c for c, r in repairs.items() if r["repair"][k][h][j]}
            for h in ("action", "domain", "fallback")
            for j in range(4)
        ]
        if k in ("near", "shared"):
            add(
                "repair-" + k,
                ("Retrieval" if k == "near" else "Edit") + " with phrase check",
                max(options, key=len),
                15,
                "ordinary" if k == "near" else "external",
                "LOOKUP",
            )
        else:
            assert max(map(len, options)) <= len(modes["repair-near"][1])
    _, picks = assignment("potential01")
    selected = set()
    for desk, (mode, index) in zip(DESKS, picks, strict=True):
        how = ("action", "domain", "fallback")[index // 4]
        selected.update(
            c for c, r in repairs.items() if d[c] == desk and r["repair"][mode][how][index % 4]
        )
    check = read(RAW / "potential01.domain.json")
    assert key(sorted(selected)) == check["exact"] and len(selected) == check["count"]
    add("by-domain", "Examples or edit by domain", selected, 15, "external", "BY-DOMAIN")
    from pointer_report import audit

    invoked = ["stages"]
    if "pointer" in extras:
        invoked.append("regular")
    if "controls" in extras:
        invoked.extend(("standard", "address"))
    for name in invoked:
        k, v, _ = audit(name + "01")
        trial("user-" + k, "At invocation, " + k, v, "attention", k.upper())
    if "bundle" in extras:
        from bound_report import analyze

        _, _, paired = analyze("bound01")
        for k, name in [("earlier", "Edit over examples and request"), ("turn", "Edit after examples")]:
            trial("bound-" + k, name, paired[k], "hybrid", "BOUND")
    if "order" in extras:
        from pair_report import score

        _, fields, *_ = score("pair01")
        for k in ("name", "phrase"):
            trial(
                "pair-" + k,
                "Second pass, " + k + " first",
                dict(items=list(fields[k].values()), facts=[15]),
                "ordinary",
                "PAIR",
            )
    if "demos" in extras:
        from subject_report import MODES

        arms = [a + "_" + MODES[(i + j) % 2] for i, a in enumerate(DESKS) for j in range(2)]
        log, g = verified("subject01", arms)
        assert all(e["kept"] == 15 and e["sha"] == logits for e in log if e["event"] == "active")
        assert [e["model"] for e in log if e["event"] == "restored"] == [None, base] * 6
        for k in MODES:
            trial(
                "extra-" + k,
                "Examples, " + k,
                dict(items=[x for a in DESKS for x in g[a + "_" + k]], facts=[15]),
                "ordinary",
                "SUBJECT",
            )
    return d, components, modes


def summary(extras):
    assert (
        __debug__
        and len(set(extras)) == len(extras)
        and set(extras) <= {"pointer", "controls", "bundle", "order", "demos"}
    )
    assert "controls" not in extras or "pointer" in extras
    d, components, m = assemble(extras)
    best = outcomes(d, components)
    ordinary = max([x for x in m.values() if x[3] == "ordinary"], key=lambda x: len(x[1]))
    ref = ordinary[1]
    strong_ordinary = {k: v for k, v in components.items() if k not in m or m[k][3] == "ordinary"}
    del strong_ordinary["calls01"]
    strongest = max(len(ref), outcomes(d, strong_ordinary)["pair"])
    changed = max(
        (x for x in m.values() if x[3] in ("attention", "terminal", "hybrid") and x[2] == 15),
        key=lambda x: len(x[1]),
    )
    print("# What would move Self-Transform past Rung 2?\n")
    print(
        f"**Rung 2.** On 128 open requests, choosing examples or an edit by domain got **{len(m['by-domain'][1])}** on replay. The best fixed prompt policy, {ordinary[0].lower()}, got **{len(ref)}**. The best edit before application checks got **{len(changed[1])}** with all 15 original facts preserved. The 90% target requires **116**.\n"
    )
    print(
        f"Against the fixed ordinary controls, a ten-point lead needs **{strongest + 13}** at matched cost. An ordinary external adapter can run the same domain rule. Against that expanded set of controls the comparison needs at least **{max(strongest, len(m['by-domain'][1])) + 13}**. These counts do not replace the [original screens](ROADMAP.md).\n"
    )
    print(
        "The [domain rule](BY-DOMAIN-RESULT.md) used the edit only for inbox and travel. An unedited combination chosen with the answers visible also got 76. Estimated CPU time at that score fell 4.23%, short of 5% even before charging for setup and switching. The comparison with the cheapest way of getting 74 was 20.67% slower. Neither estimate is a live timing result.\n"
    )
    joint = len(m['user-stages'][1] | m['by-domain'][1])
    print(
        f"Even a chooser given the answers in advance could get only **{joint}/128** by selecting one intact response from the [query and output edit](STAGES-DELTA.md) or the domain policy for each request. "
        "This does not limit corrections within a call.\n"
    )
    print("## Identical requests and exact calls\n")
    print(
        "Each call needs the operation, every field name and its exact value in order. The grader supplies the broad domain to every method. Gains and losses compare each row with the best listed ordinary policy. Facts count the worst active setting out of 15.\n"
    )
    print("| Method | Exact /128 | Gained | Lost | Facts |")
    print("|---|---:|---:|---:|---:|")
    for name, a, k, kind, doc in sorted(m.values(), key=lambda row: -len(row[1])):
        print(f"| [{name}]({doc}-RESULT.md) | {len(a)} | {len(a - ref)} | {len(ref - a)} | {k} |")
    print(
        f"\nThe strongest fixed combination of an action source and a field source among {len(components)} separate predictors got {best['pair']}. It uses {best['action']} for the operation and {best['fields']} for the fields. This search includes programs with edits and uses known outcomes. Counts in this recombination exclude the separate checks applied after generation. The phrase checks and domain choices are application rules. Their fact counts come from the underlying generation. [One 15,967-byte file](BOOK-RESULT.md) reconstructs the attention edit and its phrase checks. No edit here gets credit for physical weight mutation.\n"
    )
    print("## Is there a choice for a compiler to learn?\n")
    print(
        "This [eligibility check](ELIGIBILITY.md) covers the completed programs shown here. It gives a chooser the answers in advance. It picks one whole program per domain. The [terminal repeat](REPEAT-RESULT.md) already lost a required fact, ruling out a controller here. This additional count asks whether a hypothetical repair to stability would leave enough tasks. The terminal family acts after the final cache write. The attention family includes the original and grammar-constrained edits. The two families exclude application rules, external combinations and programs that lose a known fact.\n"
    )
    print("| Domain | Needed | Attention | Terminal | Best ordinary listed |")
    print("|---|---:|---:|---:|---:|")
    allowed_sets = [
        done
        for _, done, kept, group, _ in m.values()
        if group in ("attention", "terminal") and kept == 15
    ]
    per_domain = unfiltered = 0
    qual = [0, 0, 0]
    reached = 0
    for domain in DESKS:
        keys = {k for k, v in d.items() if v == domain}
        goal = (4 * len(keys) + 4) // 5
        scores = [
            max(
                len(done & keys)
                for _, done, kept, group, _ in m.values()
                if group == kind and kept == 15
            )
            for kind in ("attention", "terminal", "ordinary")
        ]
        per_domain += max(scores[:2])
        unfiltered += max(
            len(done & keys)
            for _, done, kept, group, _ in m.values()
            if group in ("attention", "terminal")
        )
        qual = [u + (v >= goal) for u, v in zip(qual, scores)]
        reached += max(scores[:2]) >= goal
        print(
            "| "
            + domain
            + " | "
            + str(goal)
            + "/"
            + str(len(keys))
            + " | "
            + " | ".join(map(str, scores))
            + " |"
        )
    print(
        f"\nChoosing the better program separately for each domain with all answers visible reaches {per_domain}/128. Ignoring factual losses would give {unfiltered}. Permitting a different choice for every request gives {len(set.union(*allowed_sets))}. Neither is a runnable policy.\n\nThe two families can reach 80% on "
        + str(reached)
        + " of six domains between them. Five are required. The success counts for the individual families are "
        + str(qual[0])
        + " and "
        + str(qual[1])
        + ". A selector also needs different winners, a gain at matched cost and new tasks. No selector has qualified.\n"
    )
    print("## Independent requirements\n")
    print(
        "* **Quality.** A development lead would only justify designing a fresh paired trial. The [research standard](../inkling_warp_v14/DECISION.md) also requires matched resources, all eligible controls, independent new cases, confidence bounds, broader retention, exact recovery and a separate replay. All existing reserves stay closed."
    )
    print(
        "* **Serving cost.** On [physical Doppler](PARTITION-RESULT.md) the scheduled edit saved 1.50% against examples on a known coding task. The target is 5% over the strongest alternative at matched quality. In a [long Reploid chat](CHAT-RESULT.md), later activation cut setup from 112.64 to 7.32 seconds. It solved 26/36 versus 35 with 18 examples. [Checking required inputs and converting versions](LITERAL-RESULT.md) let four examples solve 36/36 on replay."
    )
    print(
        "* **Autonomy.** The [roadmap](ROADMAP.md) requires a program that learns to choose and reuse circuits on new tasks and beats both a matched outside search and its own frozen strategy."
    )


if __name__ == "__main__":
    summary(sys.argv[1:])
