"""Items that ask for one bin's count after a list of updates, in sets that hold the list's length and its
operations fixed and vary how many of them the answer depends on. Longer lists over more bins make larger items.

Write a file: python -m competition.state_tracking.generator --split dev --n-sets 20 --out items.jsonl
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys

from .machine import OPERATIONS, run

SPLITS = ("train", "dev", "heldout")
LENGTH = 12  # operations in a list of the base size; a larger list is a multiple of it
DEPTHS = (1, 2, 4, 6, 8, 10)  # how many of LENGTH operations the answer depends on, one item of a set each
N_BINS = 4  # bins at the base size
# Lists in which every operation matters, one item of a chain set each: a depth with no other line to read.
CHAIN_LENGTHS = (*DEPTHS, LENGTH)
MAX_TRIES = 2000  # assignments of bins tried for one depth before the set's shapes are drawn again
# Every answer depends on at least one of these, so reading only the lines that name the asked bin does not give it.
ROUTING = ("swap", "copy")
SYSTEM = "You are a helpful assistant."
# Bin names and sentences, one set per split and none shared, so no split is answered by recalling another's text.
POOLS = {
    "train": ["acorn", "bison", "cactus", "delta", "eagle", "fern", "glacier", "harbor", "ivory", "jade", "kiwi", "lagoon"],
    "dev": ["amber", "birch", "cobalt", "dune", "ember", "fjord", "garnet", "heron", "indigo", "juniper", "krill", "lotus"],
    "heldout": ["alder", "brook", "coral", "drift", "elm", "flint", "grove", "hazel", "iris", "jasper", "kelp", "larch"],
}  # fmt: skip
TEMPLATES = {
    "train": {
        "start": "At the start, {counts}.",
        "count": "the {x} bin holds {n} units",
        "add": "Add {n} units to the {x} bin.",
        "remove": "Take {n} units out of the {x} bin.",
        "double": "Double what is in the {x} bin.",
        "move": "Move {n} units from the {x} bin to the {y} bin.",
        "copy": "Set the {x} bin to the same count as the {y} bin.",
        "swap": "Swap the contents of the {x} bin and the {y} bin.",
        "ask": "How many units are in the {x} bin after the last step? Answer with the number alone.",
    },
    "dev": {
        "start": "To begin with, {counts}.",
        "count": "{n} units are in the {x} bin",
        "add": "Put {n} more units into the {x} bin.",
        "remove": "Remove {n} units from the {x} bin.",
        "double": "Make the {x} bin hold twice what it holds now.",
        "move": "Shift {n} units out of the {x} bin and into the {y} bin.",
        "copy": "Change the {x} bin so that its count equals that of the {y} bin.",
        "swap": "Exchange what the {x} bin holds with what the {y} bin holds.",
        "ask": "When every step is done, how many units does the {x} bin hold? Reply with only the number.",
    },
    "heldout": {
        "start": "Initially, {counts}.",
        "count": "the {x} bin contains {n} units",
        "add": "The {x} bin receives {n} units.",
        "remove": "The {x} bin gives up {n} units.",
        "double": "The count in the {x} bin is multiplied by two.",
        "move": "{n} units leave the {x} bin and go to the {y} bin.",
        "copy": "The {x} bin is refilled or drained until it matches the {y} bin.",
        "swap": "The {x} bin and the {y} bin trade their whole contents.",
        "ask": "Once all steps are complete, what is the count in the {x} bin? Give just the number.",
    },
}


def depths_at(length: int) -> tuple[int, ...]:
    """DEPTHS scaled to a list of ``length`` operations. Raises unless ``length`` is a multiple of LENGTH."""
    if length < LENGTH or length % LENGTH:
        raise ValueError(f"a list holds a multiple of {LENGTH} operations, not {length}")
    return tuple(depth * length // LENGTH for depth in DEPTHS)


def draw_shapes(rng: random.Random, length: int) -> list[tuple[str, int | None]]:
    """``length`` operation kinds, each with its amount where its kind takes one. At most two are doublings."""
    kinds = rng.choices(list(OPERATIONS), weights=[4, 3, 1, 3, 2, 2], k=length)
    while kinds.count("double") > 2:
        kinds[kinds.index("double")] = "add"
    return [(kind, rng.randrange(2, 10) if OPERATIONS[kind][1] else None) for kind in kinds]


def place(rng: random.Random, shapes: list[tuple[str, int | None]], bins: list[str], depth: int) -> list[dict]:
    """``shapes`` as operations on ``bins`` such that the final count of the first bin, which the question asks
    about, depends on exactly ``depth`` of them, one at least a swap or a copy. Raises when no shape is one."""
    routing = [position for position, (kind, _) in enumerate(shapes) if kind in ROUTING]
    if not routing:
        raise ValueError("no shape is a swap or a copy, so no answer can depend on one")
    kept = rng.choice(routing)
    needed = {kept, *rng.sample([position for position in range(len(shapes)) if position != kept], depth - 1)}
    live = bins[0]  # walking back from the question: the bin whose count at this point decides the answer
    operations = []
    for position in reversed(range(len(shapes))):
        kind, amount = shapes[position]
        others = [name for name in bins if name != live]
        if position not in needed:
            named = rng.sample(others, OPERATIONS[kind][0])
            if kind == "copy":  # a copy the answer ignores may read the live bin; it must not write it
                named[1] = rng.choice([name for name in bins if name != named[0]])
        elif OPERATIONS[kind][0] == 1:
            named = [live]
        else:
            named = [live, rng.choice(others)]
            if kind in ROUTING:
                live = named[1]
            if kind != "copy" and rng.random() < 0.5:
                named.reverse()
        operations.append({"kind": kind, "bins": named} | ({} if amount is None else {"amount": amount}))
    operations.reverse()
    return operations


def draw_set(rng: random.Random, bins: list[str], length: int) -> dict[int, dict]:
    """One program of ``length`` operations per depth of ``depths_at(length)``, all with the same start, the same
    operation kinds and amounts in the same order and a two-digit answer, differing only in which bins the
    operations name. Each answer depends on a swap or a copy."""
    depths = depths_at(length)
    while True:
        start = {name: rng.randrange(5, 30) for name in bins}
        shapes = draw_shapes(rng, length)
        if not any(kind in ROUTING for kind, _ in shapes):
            continue
        programs = {}
        for depth in depths:
            for _ in range(MAX_TRIES):
                operations = place(rng, shapes, bins, depth)
                try:
                    answer = run(start, operations)[bins[0]]
                except ValueError:
                    continue
                if 10 <= answer <= 99:
                    programs[depth] = {"start": start, "operations": operations, "answer": answer}
                    break
            else:
                break
        if len(programs) == len(depths):
            return programs


def draw_chain_set(rng: random.Random, bins: list[str]) -> dict[int, dict]:
    """One program per length of CHAIN_LENGTHS, each the first operations of one list of LENGTH, placed so that
    the answer depends on every one of them. The list opens on a swap or a copy, so its shortest program holds
    one. All share their start and have a two-digit answer."""
    while True:
        start = {name: rng.randrange(5, 30) for name in bins}
        shapes = draw_shapes(rng, LENGTH)
        if shapes[0][0] not in ROUTING:
            shapes[0] = (rng.choice(ROUTING), None)
        programs = {}
        for length in CHAIN_LENGTHS:
            for _ in range(MAX_TRIES):
                operations = place(rng, shapes[:length], bins, depth=length)
                try:
                    answer = run(start, operations)[bins[0]]
                except ValueError:
                    continue
                if 10 <= answer <= 99:
                    programs[length] = {"start": start, "operations": operations, "answer": answer}
                    break
            else:
                break
        if len(programs) == len(CHAIN_LENGTHS):
            return programs


def render(split: str, program: dict, query: str) -> str:
    """The user's message for ``program``: the starting counts, the numbered steps and the question."""
    say = TEMPLATES[split]
    counts = ", ".join(say["count"].format(x=name, n=count) for name, count in program["start"].items())
    lines = [say["start"].format(counts=counts)]
    for number, operation in enumerate(program["operations"], 1):
        fields = {"x": operation["bins"][0], "n": operation.get("amount")}
        if len(operation["bins"]) == 2:
            fields["y"] = operation["bins"][1]
        lines.append(f"{number}. {say[operation['kind']].format(**fields)}")
    return "\n".join([*lines, "", say["ask"].format(x=query)])


def generate(split: str, n_sets: int, seed: int, length: int = LENGTH, n_bins: int = N_BINS) -> list[dict]:
    """``n_sets`` sets of ``split``, one item per depth each, on lists of ``length`` operations over ``n_bins``
    bins. An item carries its program, so a reader can check the answer with machine.run and the depth with
    machine.depends_on. Raises on an unknown split, a length ``depths_at`` refuses, or more bins than the split
    has names for."""
    if split not in SPLITS:
        raise ValueError(f"unknown split {split!r}")
    if not 3 <= n_bins <= len(POOLS[split]):
        raise ValueError(f"{split} has names for 3 to {len(POOLS[split])} bins, not {n_bins}")
    depths_at(length)
    size = "" if (length, n_bins) == (LENGTH, N_BINS) else f"-{length}x{n_bins}"
    rng = random.Random(f"{split}:{seed}:{length}x{n_bins}")
    items = []
    for index in range(n_sets):
        bins = rng.sample(POOLS[split], n_bins)
        for depth, program in draw_set(rng, bins, length).items():
            items.append(
                {
                    "item_id": f"{split}-bins{size}-{index:04d}::depth-{depth}",
                    "set_id": f"{split}-bins{size}-{index:04d}",
                    "split": split,
                    "family": "bins",
                    "depth": depth,
                    "length": length,
                    "query": bins[0],
                    "program": {"start": program["start"], "operations": program["operations"]},
                    "expected": str(program["answer"]),
                    "messages": [
                        {"role": "system", "content": SYSTEM},
                        {"role": "user", "content": render(split, program, bins[0])},
                    ],
                }
            )
    return items


def generate_chains(split: str, n_sets: int, seed: int) -> list[dict]:
    """``n_sets`` chain sets of ``split`` over N_BINS bins, one item per length of CHAIN_LENGTHS, in the fields
    ``generate`` writes. An item's depth equals its length. Raises on an unknown split."""
    if split not in SPLITS:
        raise ValueError(f"unknown split {split!r}")
    rng = random.Random(f"{split}:{seed}:chains")
    items = []
    for index in range(n_sets):
        bins = rng.sample(POOLS[split], N_BINS)
        for length, program in draw_chain_set(rng, bins).items():
            items.append(
                {
                    "item_id": f"{split}-chain-{index:04d}::length-{length}",
                    "set_id": f"{split}-chain-{index:04d}",
                    "split": split,
                    "family": "bins",
                    "depth": length,
                    "length": length,
                    "query": bins[0],
                    "program": {"start": program["start"], "operations": program["operations"]},
                    "expected": str(program["answer"]),
                    "messages": [
                        {"role": "system", "content": SYSTEM},
                        {"role": "user", "content": render(split, program, bins[0])},
                    ],
                }
            )
    return items


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split", choices=SPLITS, required=True)
    ap.add_argument("--n-sets", type=int, default=20, help=f"sets to generate; each makes {len(DEPTHS)} items")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--length", type=int, default=LENGTH, help=f"operations in a list, a multiple of {LENGTH}")
    ap.add_argument("--n-bins", type=int, default=N_BINS)
    ap.add_argument("--chains", action="store_true", help="lists of 1 to LENGTH operations that all matter")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.chains and (a.length, a.n_bins) != (LENGTH, N_BINS):
        ap.error("--chains takes neither --length nor --n-bins")
    items = (
        generate_chains(a.split, a.n_sets, a.seed)
        if a.chains
        else generate(a.split, a.n_sets, a.seed, a.length, a.n_bins)
    )
    blob = "".join(json.dumps(item, sort_keys=True) + "\n" for item in items)
    with open(a.out, "w") as f:
        f.write(blob)
    sys.stdout.write(f"{blob.count(chr(10))} items, sha256 {hashlib.sha256(blob.encode()).hexdigest()}\n")


if __name__ == "__main__":
    main()
