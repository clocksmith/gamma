"""A tiny machine over named bins of whole units: the six operations an item may use, what a list of them leaves in
each bin, and which of them the final count of one bin depends on. Nothing here runs text as code.
"""

from __future__ import annotations

# kind -> (how many bins it names, whether it carries an amount)
OPERATIONS = {
    "add": (1, True),
    "remove": (1, True),
    "double": (1, False),
    "move": (2, True),
    "copy": (2, False),
    "swap": (2, False),
}


def run(start: dict[str, int], operations: list[dict], allow_negative: bool = False) -> dict[str, int]:
    """The count in every bin after ``operations`` are applied in order to ``start``. An operation is a dict with
    ``kind``, ``bins`` and, where its kind takes one, ``amount``; "copy" sets the first bin to the second's count.
    Raises ValueError on an unknown kind or bin, and on a count below zero unless ``allow_negative``."""
    state = dict(start)
    for position, operation in enumerate(operations):
        kind, bins = operation["kind"], operation["bins"]
        if kind not in OPERATIONS or len(bins) != OPERATIONS[kind][0] or len(set(bins)) != len(bins):
            raise ValueError(f"operation {position} is not one of {tuple(OPERATIONS)} on distinct bins: {operation}")
        if any(name not in state for name in bins):
            raise ValueError(f"operation {position} names a bin the start does not hold: {operation}")
        first = bins[0]
        if kind == "add":
            state[first] += operation["amount"]
        elif kind == "remove":
            state[first] -= operation["amount"]
        elif kind == "double":
            state[first] *= 2
        elif kind == "move":
            state[first] -= operation["amount"]
            state[bins[1]] += operation["amount"]
        elif kind == "copy":
            state[first] = state[bins[1]]
        else:
            state[first], state[bins[1]] = state[bins[1]], state[first]
        if not allow_negative and min(state.values()) < 0:
            raise ValueError(f"operation {position} takes a bin below zero: {operation}")
    return state


def depends_on(operations: list[dict], query: str) -> list[int]:
    """The positions of the operations the final count of ``query`` depends on, in order: its backward slice. A
    move changes each of its two bins by a fixed amount, so it joins the slice when either bin matters and makes
    neither depend on the other."""
    relevant, kept = {query}, []
    for position in reversed(range(len(operations))):
        kind, bins = operations[position]["kind"], operations[position]["bins"]
        if kind == "copy":
            if bins[0] in relevant:
                kept.append(position)
                relevant = (relevant - {bins[0]}) | {bins[1]}
        elif relevant & set(bins):
            kept.append(position)
            if kind == "swap":
                relevant = {bins[1] if name == bins[0] else bins[0] if name == bins[1] else name for name in relevant}
    return sorted(kept)
