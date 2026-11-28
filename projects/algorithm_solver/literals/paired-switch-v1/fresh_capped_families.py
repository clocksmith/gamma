"""Fresh development fixtures for the capped first-call comparison.

The named manual, compact alias signature, and trained-row demonstrations all
come from the same helper contract. The ordinary arm constructs a shorter
named exposure on demand. Development cases and solutions are kept out of
that construction and the demonstration corpus.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass

from helpers import HELPER_SPECS, HelperSpec


def quota_parts(weights, seats, pivot):
    """Return the lower quotas and the ordered indices awarded one extra seat."""
    total = sum(weights)
    if total == 0:
        return [0] * len(weights), []
    bases = [(w * seats) // total for w in weights]
    n = len(weights)
    by_priority = sorted(range(n), key=lambda i: (-(weights[i] * seats % total), (i - pivot) % n))
    return bases, by_priority[:seats - sum(bases)]


def triad_reading(notes):
    """Classify a pitch-class triad and report its root relative to the bass."""
    classes = {p % 12 for p in notes}
    for root in classes:
        shape = {(p - root) % 12 for p in classes}
        if shape == {0, 4, 7} or shape == {0, 3, 7}:
            return (1 if 4 in shape else -1), (root - min(notes)) % 12
    return 0, 0


def tile_matches(source, target):
    """Bit k denotes clockwise rotation k; bit 4+k mirrors columns first."""
    if len(source) != len(target):
        return 0
    mask = 0
    for mirror in (False, True):
        image = [row[::-1] if mirror else row[:] for row in source]
        for turns in range(4):
            if image == target:
                mask |= 1 << (4 * mirror + turns)
            image = [list(row) for row in zip(*image[::-1])]
    return mask


@dataclass(frozen=True)
class ReturnContract:
    layout: str
    field_rules: tuple[str, ...]
    boundary_rule: str

    def prose(self):
        return ". ".join((*self.field_rules, self.boundary_rule)) + "."


_RETURN_CONTRACTS = {
    "quota_parts": ReturnContract(
        "(floors, extras)",
        ("floors are lower quotas", "extras lists winner indices in descending remainder order",
         "ties start at pivot cyclically"),
        "Zero total weight yields all zeros and no winners",
    ),
    "triad_reading": ReturnContract(
        "(quality, offset)",
        ("quality is 1 for major or -1 for minor",
         "offset is root minus lowest input note modulo 12"),
        "Unrecognized chords return (0, 0)",
    ),
    "tile_matches": ReturnContract(
        "mask",
        ("Bit k is set for k clockwise quarter-turns mapping source to target",
         "bit 4+k reverses columns first"),
        "Zero means no match",
    ),
}


def construct_summary(helper_name: str) -> str:
    """Construct the whole named exposure from the shared return schema on each call."""
    spec = FRESH_HELPER_SPECS[helper_name]
    # The manual stores its assignment convention in the first sentence. The
    # remaining sentences give its field meanings and boundary rule. Extract
    # those sentences unchanged; no task, reference, or case is an input.
    _, separator, rules = spec.operand_convention.format(OP=spec.name).partition(". ")
    if not separator or not rules:
        raise ValueError(f"Missing return rules for {helper_name}")
    return f"{spec.signature}. {rules}"


def _demo(label, args, expected):
    return {
        "label": label, "args": args, "expected": expected,
        "args_repr": ", ".join(map(repr, args)), "expected_repr": repr(expected),
    }


def _helper(implementation, family, params, description, demos):
    name = implementation.__name__
    contract = _RETURN_CONTRACTS[name]
    lhs = contract.layout.strip("()")
    return HelperSpec(
        name=name,
        family=family,
        signature=f"{name}{params} -> {contract.layout}",
        call_template=f"{lhs} = {{OP}}{params}",
        description=description,
        operand_convention=f"Assign {lhs} = {{OP}}{params}. {contract.prose()}",
        syntax_mask_regex=r"\b[A-Za-z_]\w*\s*=\s*{OP}\([^()\n]+\)",
        implementation=implementation,
        boundary_cases=tuple(demos),
    )


QUOTA = _helper(
    quota_parts, "seat_apportionment", "(weights, seats, pivot)",
    "Split nonnegative seats among nonnegative integer weights. Divide each weight times seats "
    "by the weight sum, round down and distribute the remaining seats to distinct indices with "
    "the largest fractional remainders. Break ties by index order starting at pivot and wrapping. "
    "Return newly allocated lists and leave inputs intact.",
    [
        _demo("cyclic_tie", ([3, 3, 3, 3], 6, 3), ([1, 1, 1, 1], [3, 0])),
        _demo("whole_quotas", ([7, 0, 7], 8, 2), ([4, 0, 4], [])),
        _demo("weightless", ([0, 0, 0], 9, 1), ([0, 0, 0], [])),
        _demo("ranked_extras", ([10, 4, 2], 5, 1), ([3, 1, 0], [2])),
    ],
)
TRIAD = _helper(
    triad_reading, "musical_triad_inversions", "(notes)",
    "Integer notes are semitones. Ignore duplicates and octave when comparing distinct pitch "
    "classes to exactly a transposition of {0, 4, 7} for major or {0, 3, 7} for minor. "
    "The bass is the lowest original note even if unsorted. Report its distance up to the root.",
    [
        _demo("major_on_its_third", ([71, 67, 62],), (1, 5)),
        _demo("minor_in_root_position", ([9, 12, 16, 21],), (-1, 0)),
        _demo("incomplete", ([8, 20, 12],), (0, 0)),
        _demo("empty_voicing", ([],), (0, 0)),
    ],
)
TILE = _helper(
    tile_matches, "square_tile_symmetries", "(source, target)",
    "Compare square integer matrices under all eight symmetries. Reverse every row for a "
    "left-right reflection. Then apply zero to three clockwise quarter turns. Each symmetry "
    "can match independently. Dimensions must match, and all matching bits are included.",
    [
        _demo("all_symmetries", ([[9]], [[9]]), 255),
        _demo("quarter_turn", ([[21, 22], [23, 24]], [[23, 21], [24, 22]]), 2),
        _demo("axes", ([[21, 22], [22, 21]], [[21, 22], [22, 21]]), 165),
        _demo("size_mismatch", ([[1]], [[1, 1], [1, 1]]), 0),
    ],
)

FRESH_HELPER_SPECS = {spec.name: spec for spec in (QUOTA, TRIAD, TILE)}


@contextmanager
def fresh_helper_bindings():
    """Temporarily expose these helpers to the legacy verifier and training code."""
    for name, spec in FRESH_HELPER_SPECS.items():
        if name in HELPER_SPECS and HELPER_SPECS[name] is not spec:
            raise ValueError(f"Existing helper contract conflicts with fresh fixture {name}")
    added = {name: spec for name, spec in FRESH_HELPER_SPECS.items() if name not in HELPER_SPECS}
    HELPER_SPECS.update(added)
    try:
        yield
    finally:
        for name in added:
            del HELPER_SPECS[name]


FRESH_PROBLEMS = []
FRESH_FORCED_CALL_SPECS = {}


def _task(helper, signature, statement, prefix, operands, decisions, tail, attempts, public, hidden):
    entry = signature.split("(", 1)[0]
    header = f"def {signature}:\n"
    # Prefix may contain a loop. The leaf indentation fixes the same first call
    # for both spellings. Each distractor replaces precisely the immediate decision.
    before = header + prefix + "res = "
    args = operands + "\n"
    indent = before.rsplit("\n", 1)[-1].removesuffix("res = ")
    choices = [indent + line + "\n" for line in decisions]
    reference_post = choices[0] + tail
    pid = "fresh_" + entry
    FRESH_FORCED_CALL_SPECS[pid] = {
        "pre_call_code": before, "forced_call_args": args,
        "correct_next_decision": choices[0], "wrong_next_decisions": choices[1:],
        "reference_post_call": reference_post,
    }
    def cases(items):
        return [{"label": label, "args": arguments, "expected": expected} for label, arguments, expected in items]

    FRESH_PROBLEMS.append({
        "problem_id": pid, "family": helper.family, "helper_name": helper.name, "entry_point": entry,
        "utility_regime": "repeatedly_useful" if "{OP}" in tail else "useful_once",
        "statement": f"Implement {signature}. {statement}",
        "reference_with_helper": before + "{OP}" + args + reference_post,
        "failed_attempts": [header + code for code in attempts],
        "public_cases": cases(public), "hidden_cases": cases(hidden),
    })


_QUOTA_RULE = (
    "Use largest-remainder apportionment. For nonnegative integer weights and seat count, "
    "assign lower quotas, then one seat per winning index in descending fractional-remainder "
    "order. Break ties in cyclic index order from pivot. All-zero weights receive zero seats."
)

_task(
    QUOTA, "seat_vector(weights, seats, pivot)",
    _QUOTA_RULE + " Return the final per-index seat counts in input order.",
    "    ", "(weights, seats, pivot)",
    ["floors, extras = res", "extras, floors = res", "floors, extras = res[0], []"],
    "    for i in extras:\n        floors[i] += 1\n    return floors\n",
    [
        "    total = max(1, sum(weights))\n    return [w * seats // total for w in weights]\n",
        "    total = max(1, sum(weights))\n    return [round(w * seats / total) for w in weights]\n",
    ],
    [
        ("cyclic_priority", [[1, 1, 1], 2, 1], [0, 1, 1]),
        ("unequal_quotas", [[7, 5, 3], 5, 2], [2, 2, 1]),
    ],
    [
        ("wraparound", [[2, 2, 2, 2], 7, 3], [2, 2, 1, 2]),
        ("all_zero", [[0, 0], 4, 0], [0, 0]),
        ("zero_seats", [[5, 1, 9], 0, 2], [0, 0, 0]),
        ("zero_weight", [[0, 1, 3], 2, 1], [0, 1, 1]),
        ("integer_precision", [[2**60, 2**60 + 1], 1, 0], [0, 1]),
    ],
)

_task(
    QUOTA, "lost_seats(weights, seats, pivot)",
    _QUOTA_RULE + " Return the sorted indices that receive fewer seats when the house grows "
    "from seats to seats+1, using the same weights and pivot.",
    "    ", "(weights, seats, pivot)",
    ["old, bonus = res", "bonus, old = res", "old, bonus = res[0], []"],
    "    new, extra = {OP}(weights, seats + 1, pivot)\n"
    "    return [i for i in range(len(old)) if old[i] + (i in bonus) > new[i] + (i in extra)]\n",
    [
        "    return [i for i, w in enumerate(weights) if w == 0]\n",
        "    s = max(1, sum(weights))\n    return [i for i,w in enumerate(weights) if round(w*seats/s) > round(w*(seats+1)/s)]\n",
    ],
    [
        ("loss_on_growth", [[5, 3, 1], 4, 0], [2]),
        ("unchanged_order", [[1, 3, 9], 5, 2], []),
    ],
    [
        ("two_losses", [[1500, 1500, 900, 500, 500, 200], 25, 0], [3, 4]),
        ("no_weight", [[0, 0, 0], 3, 2], []),
        ("reordered", [[1, 3, 5], 4, 2], [0]),
        ("zero_to_one", [[1, 1, 0], 0, 1], []),
        ("larger_quotas", [[10, 6, 2], 13, 0], [2]),
    ],
)

_task(
    QUOTA, "delegation_record(rounds, party)",
    _QUOTA_RULE + " Each round is [weights, seats, pivot], with the same parties. "
    "Return [total seats received by party over all rounds, number of rounds where party "
    "won a remainder seat]. The party is a valid zero-based index in every round.",
    "    total = bonuses = 0\n    for weights, seats, pivot in rounds:\n        ", "(weights, seats, pivot)",
    ["floor, extra = res", "extra, floor = res", "floor, extra = res[0], []"],
    "        bonus = int(party in extra)\n        total += floor[party] + bonus\n        bonuses += bonus\n"
    "    return [total, bonuses]\n",
    [
        "    seats = sum(w[party]*n//max(1,sum(w)) for w,n,p in rounds)\n    return [seats, 0]\n",
        "    vals = [round(w[party]*n/max(1,sum(w))) for w,n,p in rounds]\n    return [sum(vals), sum(v>0 for v in vals)]\n",
    ],
    [
        ("alternating_ties", [[[[1, 1], 3, 1], [[1, 1], 3, 0]], 1], [3, 1]),
        ("two_kinds", [[[[2, 0, 1], 4, 0], [[0, 0, 0], 1, 2]], 0], [3, 1]),
    ],
    [
        ("no_rounds", [[], 0], [0, 0]),
        ("ordinary_exact", [[[[2, 4], 3, 1]], 1], [2, 0]),
        ("last_index", [[[[1, 1, 1], 2, 2], [[1, 1, 1], 1, 2]], 2], [2, 2]),
        ("zero_and_positive", [[[[0, 4], 7, 0], [[6, 2], 7, 1]], 0], [5, 0]),
    ],
)

_TRIAD_RULE = (
    "Notes are integer semitones. A triad consists of exactly three distinct pitch classes "
    "modulo 12: major has intervals 0,4,7 from its root, minor has 0,3,7. Octave doublings "
    "are allowed. The bass is the smallest input pitch."
)

_task(
    TRIAD, "triad_inversion(notes)",
    _TRIAD_RULE + " Return 0, 1, or 2 according as the bass is the root, third, or fifth; "
    "return -1 for an unrecognized voicing.",
    "    ", "(notes)",
    ["quality, offset = res", "offset, quality = res", "quality, offset = res[0], -res[1] % 12"],
    "    if not quality:\n        return -1\n    return 0 if offset == 0 else 2 if offset == 5 else 1\n",
    [
        "    return 0 if len(set(notes)) == 3 else -1\n",
        "    classes = sorted({n % 12 for n in notes})\n    return classes.index(min(notes) % 12) if len(classes)==3 else -1\n",
    ],
    [
        ("first_inversion", [[16, 19, 24]], 1),
        ("second_inversion_minor", [[7, 12, 15]], 2),
        ("not_a_triad", [[0, 6, 7]], -1),
    ],
    [
        ("negative_bass", [[-3, 0, 4, 9]], 0),
        ("two_octaves", [[28, 19, 31, 24]], 2),
        ("empty", [[]], -1),
        ("diminished", [[0, 3, 6]], -1),
        ("inverted_minor", [[22, 10, 14, 19]], 1),
    ],
)

_task(
    TRIAD, "root_motion(voicings)",
    _TRIAD_RULE + " Count adjacent pairs of recognized voicings whose second root is a "
    "perfect fourth (five semitones modulo 12) above the first. An invalid voicing breaks adjacency.",
    "    previous = None\n    count = 0\n    for notes in voicings:\n        ", "(notes)",
    ["quality, offset = res", "offset, quality = res", "quality, offset = res[0], -res[1] % 12"],
    "        root = (min(notes) + offset) % 12 if quality else None\n"
    "        if previous is not None and root is not None and (root - previous) % 12 == 5:\n"
    "            count += 1\n        previous = root\n    return count\n",
    [
        "    return sum((min(b)-min(a))%12==5 for a,b in zip(voicings,voicings[1:]) if a and b)\n",
        "    roots = [min(n%12 for n in v) for v in voicings if v]\n"
        "    return sum((b-a)%12==5 for a,b in zip(roots,roots[1:]))\n",
    ],
    [
        ("different_bass_steps", [[[4, 7, 12], [5, 9, 12], [17, 22, 25]]], 2),
        ("gap", [[[0, 4, 7], [], [5, 8, 12]]], 0),
    ],
    [
        ("one", [[[7, 11, 14]]], 0),
        ("empty_series", [[]], 0),
        ("unsorted_sequence", [[[14, 7, 11], [7, 0, 3], [12, 17, 20], [1]]], 2),
        ("descending_fifths", [[[10, 14, 17], [3, 7, 10], [8, 11, 15], [1, 5, 8]]], 3),
        ("repeated_roots", [[[0, 4, 7], [3, 7, 12], [8, 12, 17]]], 1),
    ],
)

_task(
    TRIAD, "parallel_pairs(left, right)",
    _TRIAD_RULE + " Return the indices i where left[i] and right[i] are recognized "
    "triads with the same root and opposite quality (major versus minor). Compare through "
    "the shorter list and keep ascending order.",
    "    indices = []\n    for i, (a, b) in enumerate(zip(left, right)):\n        ", "(a)",
    ["qa, da = res", "da, qa = res", "qa, da = res[0], -res[1] % 12"],
    "        qb, db = {OP}(b)\n        if qa and qb == -qa and (min(a)+da-min(b)-db) % 12 == 0:\n"
    "            indices.append(i)\n    return indices\n",
    [
        "    return [i for i,(a,b) in enumerate(zip(left,right)) if a and b and min(a)%12==min(b)%12]\n",
        "    return [i for i,(a,b) in enumerate(zip(left,right)) if len(set(a)&set(b))==2]\n",
    ],
    [
        ("octave_and_inversion", [[[-8, -5, 0], [2, 6, 9]], [[7, 12, 15], [2, 6, 9]]], [0]),
        ("invalid_pair", [[[0, 2, 7], []], [[0, 3, 7], []]], []),
    ],
    [
        ("wrap_roots", [[[3, 6, 11], [4, 8, 11]], [[-7, -2, 2], [7, 11, 16]]], [1]),
        ("unequal_series", [[[5, 9, 12], [0, 4, 7]], [[12, 17, 20]]], [0]),
        ("two_qualities", [[[0, 3, 7], [9, 13, 16], [7, 11, 14]],
                           [[4, 7, 12], [12, 16, 21], [0, 3, 7]]], [0, 1]),
        ("bass_on_the_third", [[[9, 12, 17]], [[5, 8, 12]]], [0]),
        ("no_left", [[], [[4, 7, 12]]], []),
    ],
)

_TILE_RULE = (
    "A tile is a nonempty square integer matrix. Operations 0..3 rotate the source 0..3 "
    "clockwise quarter turns. Operations 4..7 first reverse each row (left-right mirror), "
    "then rotate 0..3 clockwise turns. A match must equal the target exactly."
)
_A = [[1, 2], [3, 4]]
_R = [[3, 1], [4, 2]]
_R2 = [[4, 3], [2, 1]]
_R3 = [[2, 4], [1, 3]]
_M = [[2, 1], [4, 3]]
_MR = [[4, 2], [3, 1]]
_DIAG = [[1, 0], [0, 1]]
_ANTI = [[0, 1], [1, 0]]
_X = [[2, 2], [2, 2]]

_task(
    TILE, "cheapest_orientation(source, target)",
    _TILE_RULE + " A mirror costs two, each clockwise turn costs one. Among matching operations "
    "return the ID with least cost, breaking ties by smallest ID. Return -1 when none match.",
    "    ", "(source, target)",
    ["valid = [k for k in range(8) if res & (1 << k)]",
     "valid = [k for k in range(8) if res & (1 << (7-k))]",
     "valid = [k for k in range(4) if res & (1 << k)]"],
    "    return min(valid, key=lambda k: (k % 4 + 2 * (k // 4), k), default=-1)\n",
    [
        "    for k in range(4):\n        if source == target: return k\n"
        "        source = [list(row) for row in zip(*source[::-1])]\n    return -1\n",
        "    if source==target: return 0\n    if sorted(sum(source,[]))==sorted(sum(target,[])): return 1\n    return -1\n",
    ],
    [
        ("mirror_only", [_A, _MR], 5),
        ("clockwise_three", [_A, _R3], 3),
        ("different_content", [_A, _X], -1),
    ],
    [
        ("high_id_orbit", [_A, [[1, 3], [2, 4]]], 7),
        ("multiple_choices", [_DIAG, _ANTI], 1),
        ("same_cells", [_X, _X], 0),
        ("different_side", [_A, [[1]]], -1),
        ("cheap_mirror_over_three_turns", [[[2, 1], [3, 2]], [[1, 2], [2, 3]]], 4),
    ],
)

_task(
    TILE, "pair_classes(pairs)",
    _TILE_RULE + " Return [number of pairs with any rotation-only match, number that match only "
    "after a mirror, number with no match]. Count each [source,target] pair once in this priority order.",
    "    counts = [0, 0, 0]\n    for source, target in pairs:\n        ", "(source, target)",
    ["rotations = res & 15", "rotations = res >> 4", "rotations = res & 1"],
    "        counts[0 if rotations else 1 if res else 2] += 1\n    return counts\n",
    [
        "    exact = sum(a==b for a,b in pairs)\n    return [exact, 0, len(pairs)-exact]\n",
        "    same = sum(sorted(sum(a,[]))==sorted(sum(b,[])) for a,b in pairs)\n    return [same, 0, len(pairs)-same]\n",
    ],
    [
        ("three_classes", [[[_A, _R], [_A, _MR], [_A, _X]]], [1, 1, 1]),
        ("symmetric_priority", [[[_DIAG, _ANTI], [_A, _M]]], [1, 1, 0]),
    ],
    [
        ("empty", [[]], [0, 0, 0]),
        ("mirror_and_rotation", [[[_R, _M], [_R, _R3], [_X, _X]]], [2, 1, 0]),
        ("dimension_mismatch", [[[[[1]], _A], [_X, [[2]]]]], [0, 0, 2]),
        ("identical_histogram_unrelated", [[[_A, [[1, 2], [4, 3]]], [_R3, _A]]], [1, 0, 1]),
    ],
)

_task(
    TILE, "shared_symmetries(pairs)",
    _TILE_RULE + " Return in increasing order the operation IDs that match for every [source,target] "
    "pair. With zero pairs return all eight IDs.",
    "    common = 255\n    for source, target in pairs:\n        ", "(source, target)",
    ["common &= res", "common |= res", "common = res"],
    "    return [k for k in range(8) if common & (1 << k)]\n",
    [
        "    return [0] if all(a==b for a,b in pairs) else []\n",
        "    return list(range(8)) if all(sorted(sum(a,[]))==sorted(sum(b,[])) for a,b in pairs) else []\n",
    ],
    [
        ("shared_mirror", [[[_A, _M], [_DIAG, _ANTI]]], [4]),
        ("incompatible", [[[_A, _R], [_A, _M]]], []),
    ],
    [
        ("all_operations", [[]], list(range(8))),
        ("several", [[[_DIAG, _DIAG], [_X, _X]]], [0, 2, 5, 7]),
        ("none_after_content_mismatch", [[[_A, _X], [_A, _R2]]], []),
        ("same_quarter_turn", [[[_A, _R], [_R3, _A], [_X, _X]]], [1]),
    ],
)
