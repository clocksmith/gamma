"""A label-free upper bound on every selector over the frozen candidate set."""

import itertools, json, math


def bounds(options, ref):
    # Maximum number of decisions any controller could change vs ref.
    # Even a clairvoyant strategy cannot gain a point without changing one.
    cap = [
        max(sum(x != y for x, y in zip(candidate, r)) for candidate in group)
        for group, r in zip(options, ref)
    ]
    blocks = sum(x > 0 for x in cap)
    # Exact right-tail block sign flips include every sign pattern that
    # leaves the possibly changed blocks untouched.
    return dict(
        max_possible_gain=sum(cap),
        possibly_changed_blocks=blocks,
        raw_p_floor=2.0 ** (-blocks),
        per_block_disagreements=cap,
    )


def selftest():
    for rows in itertools.product((-2, -1, 0, 1, 2), repeat=4):
        p = (
            sum(
                sum(x * y for x, y in zip(rows, s)) >= sum(rows)
                for s in itertools.product((-1, 1), repeat=4)
            )
            / 16
        )
        assert p >= 2.0 ** (-sum(x != 0 for x in rows))
    opts = [[(0, 0), (0, 1)], [(1, 0), (1, 0)]]
    ref = [(0, 0), (1, 0)]
    for labels in itertools.product([0, 1], repeat=4):
        for arm in itertools.product(*opts):
            gain = sum(
                int(x == y) - int(z == y)
                for x, y, z in zip(sum(arm, ()), labels, sum(ref, ()))
            )
            assert gain <= bounds(opts, ref)["max_possible_gain"]


if __name__ == "__main__":
    selftest()
    inputs = json.load(open("menu.json"))
    trace = json.load(open("trace.json"))
    options = [
        [tuple(v > 0 for v in x["margins"].values()) for x in group]
        for group in inputs.values()
    ]
    ref = [o[trace[b]["fixed"]["j"]] for o, b in zip(options, inputs)]
    chosen = [[o[trace[b]["evolving"]["j"]]] for o, b in zip(options, inputs)]
    out = dict(
        menu_vs_base=bounds(options, [g[0] for g in options]),
        menu_vs_fixed=bounds(options, ref),
        evolving_vs_fixed=bounds(chosen, ref),
        minimum_changed_blocks_for_raw_p=math.ceil(-math.log2(0.025)),
    )
    print(json.dumps(out, indent=2))
