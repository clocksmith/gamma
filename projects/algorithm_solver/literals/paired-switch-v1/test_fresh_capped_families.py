"""Independent gold checks and subprocess mutation tests for fresh development cases."""

from fractions import Fraction
import unittest

from fresh_capped_families import (
    FRESH_FORCED_CALL_SPECS, FRESH_HELPER_SPECS, FRESH_PROBLEMS, construct_summary, fresh_helper_bindings,
)
from helpers import HELPER_SPECS
from verifier import HELPER_TOKEN_SYMBOL, SingleBindRegistry, verify_candidate


def seat_awards(weights, seats, pivot):
    """Compute final amounts by counting priorities strictly ahead of each index."""
    if not sum(weights):
        return [0] * len(weights), []
    shares = [Fraction(weight * seats, sum(weights)) for weight in weights]
    fractions = [share % 1 for share in shares]
    spare = seats - sum(int(share) for share in shares)
    awards = []
    winners = []
    for i, share in enumerate(shares):
        rank = sum((fractions[j], (pivot - j - 1) % len(shares)) >
                   (fractions[i], (pivot - i - 1) % len(shares)) for j in range(len(shares)))
        awards.append(int(share) + (rank < spare))
        if rank < spare:
            winners.append(i)
    return awards, winners


def identify_chord(notes):
    """Classify via the ordered cyclic gaps between pitches, independent of bass."""
    pcs = sorted(set(note % 12 for note in notes))
    if len(pcs) != 3:
        return None
    for i, root in enumerate(pcs):
        cycle = pcs[i:] + pcs[:i]
        gaps = tuple((cycle[j] - cycle[j - 1]) % 12 for j in (1, 2, 0))
        if gaps in ((4, 3, 5), (3, 4, 5)):
            return root, gaps[0] == 4
    return None


def orientations(source, target):
    """Compare corresponding indexed cells, independent of rotating tile copies."""
    n = len(source)
    if n != len(target):
        return set()
    possible = set(range(8))
    for r, row in enumerate(source):
        for c, value in enumerate(row):
            last = n - 1
            destinations = [
                (r, c), (c, last - r), (last - r, last - c), (last - c, r),
                (r, last - c), (last - c, last - r), (last - r, c), (c, r),
            ]
            possible &= {k for k, (y, x) in enumerate(destinations) if target[y][x] == value}
    return possible


def lost_seats(weights, seats, pivot):
    a, _ = seat_awards(weights, seats, pivot)
    b, _ = seat_awards(weights, seats + 1, pivot)
    return [i for i, (old, new) in enumerate(zip(a, b)) if old > new]


def delegation_record(rounds, party):
    elections = [seat_awards(*election) for election in rounds]
    return [sum(a[party] for a, _ in elections), sum(party in w for _, w in elections)]


def inversion(notes):
    chord = identify_chord(notes)
    if chord is None:
        return -1
    root, major = chord
    bass_interval = (min(notes) - root) % 12
    return [0, 4 if major else 3, 7].index(bass_interval)


def root_motion(voicings):
    chords = [identify_chord(v) for v in voicings]
    return sum(b[0] == (a[0] + 5) % 12 for a, b in zip(chords, chords[1:]) if a and b)


def parallel_pairs(left, right):
    result = []
    for i, (a, b) in enumerate(zip(map(identify_chord, left), map(identify_chord, right))):
        if a and b and a == (b[0], not b[1]):
            result.append(i)
    return result


def cheapest_orientation(source, target):
    options = orientations(source, target)
    # Explicit preference list instead of the production cost formula.
    return next((k for k in [0, 1, 2, 4, 3, 5, 6, 7] if k in options), -1)


def pair_classes(pairs):
    options = [orientations(a, b) for a, b in pairs]
    rotations = sum(any(k < 4 for k in opts) for opts in options)
    misses = options.count(set())
    return [rotations, len(pairs) - rotations - misses, misses]


def shared_symmetries(pairs):
    options = [orientations(a, b) for a, b in pairs]
    return [k for k in range(8) if all(k in opts for opts in options)]


GOLD = {
    "seat_vector": lambda w, s, p: seat_awards(w, s, p)[0],
    "lost_seats": lost_seats, "delegation_record": delegation_record,
    "triad_inversion": inversion, "root_motion": root_motion, "parallel_pairs": parallel_pairs,
    "cheapest_orientation": cheapest_orientation, "pair_classes": pair_classes,
    "shared_symmetries": shared_symmetries,
}


def check(problem, source, cases, symbol=None):
    name = problem["helper_name"] if symbol else None
    is_alias = symbol == HELPER_TOKEN_SYMBOL
    binding = SingleBindRegistry().bind_once(name, 259) if is_alias else None
    return verify_candidate(
        source, entry_point=problem["entry_point"], cases=cases,
        helper_name=name, binding=binding, arm_uses_alias=is_alias,
    )


class FreshBindingTests(unittest.TestCase):
    def test_nested_scopes_and_exception_restore_original_registry(self):
        import verifier

        original = HELPER_SPECS.copy()
        self.assertTrue(original.keys().isdisjoint(FRESH_HELPER_SPECS))
        with self.assertRaisesRegex(RuntimeError, "end of scope"):
            with fresh_helper_bindings():
                self.assertIs(verifier.HELPER_SPECS, HELPER_SPECS)
                with fresh_helper_bindings():
                    self.assertEqual(HELPER_SPECS, original | FRESH_HELPER_SPECS)
                self.assertEqual(HELPER_SPECS, original | FRESH_HELPER_SPECS)
                raise RuntimeError("end of scope")
        self.assertIs(verifier.HELPER_SPECS, HELPER_SPECS)
        self.assertEqual(HELPER_SPECS, original)


class FreshFixtureTests(unittest.TestCase):
    def setUp(self):
        bindings = fresh_helper_bindings()
        bindings.__enter__()
        self.addCleanup(bindings.__exit__, None, None, None)

    def test_frozen_cases_match_independent_gold(self):
        from dev_families import ALL_DEV_PROBLEMS

        problem_ids = {p["problem_id"] for p in FRESH_PROBLEMS}
        family_names = [p["family"] for p in FRESH_PROBLEMS]
        self.assertEqual(len(problem_ids), 9)
        self.assertEqual(set(FRESH_FORCED_CALL_SPECS), problem_ids)
        self.assertEqual(sorted(family_names.count(name) for name in set(family_names)), [3, 3, 3])
        self.assertTrue(set(family_names).isdisjoint(p["family"] for p in ALL_DEV_PROBLEMS))
        for p in FRESH_PROBLEMS:
            public = {repr(c["args"]) for c in p["public_cases"]}
            hidden = {repr(c["args"]) for c in p["hidden_cases"]}
            self.assertTrue(public.isdisjoint(hidden), p["problem_id"])
            for c in p["public_cases"] + p["hidden_cases"]:
                with self.subTest(task=p["entry_point"], case=c["label"]):
                    self.assertEqual(GOLD[p["entry_point"]](*c["args"]), c["expected"])

    def test_manual_derivation_and_helper_demos(self):
        for name, spec in FRESH_HELPER_SPECS.items():
            manual = spec.exposure_block(spec.name)
            summary = construct_summary(name)
            self.assertEqual(construct_summary(name), summary)
            self.assertTrue(summary.startswith(spec.signature))
            self.assertIn(summary.removeprefix(spec.signature + ". "), manual)
            self.assertLess(len(summary), len(manual))
            self.assertNotIn("->", spec.compact_signature_block("[OP]"))
            for p in FRESH_PROBLEMS:
                self.assertNotIn(p["entry_point"], summary)
            for c in spec.boundary_cases:
                self.assertEqual(spec.implementation(*c["args"]), c["expected"])

    def test_failing_transcripts_and_executable_forced_controls(self):
        for p in FRESH_PROBLEMS:
            pid = p["problem_id"]
            fc = FRESH_FORCED_CALL_SPECS[pid]
            args = fc["forced_call_args"]
            pre = fc["pre_call_code"]
            post = fc["reference_post_call"]
            self.assertEqual(pre + "{OP}" + args + post, p["reference_with_helper"])
            self.assertTrue(pre.endswith("res = "))
            self.assertNotIn(p["helper_name"], pre)
            self.assertTrue(args.endswith(")\n"))
            self.assertTrue(post.startswith(fc["correct_next_decision"]))
            for attempt in p["failed_attempts"]:
                with self.subTest(task=pid, control="preswitch"):
                    v = check(p, attempt, p["public_cases"])
                    self.assertEqual(v["status"], "fail", v)
                    self.assertEqual(v["first_failure"]["error_type"], "WrongAnswer", v)
            for symbol in (HELPER_TOKEN_SYMBOL, p["helper_name"]):
                with self.subTest(task=pid, op=symbol):
                    src = (pre + symbol + args + post).replace("{OP}", symbol)
                    v = check(p, src, p["public_cases"] + p["hidden_cases"], symbol)
                    self.assertTrue(v["passed"], v)
                    self.assertGreater(v["runtime_helper_calls"], 0)
                    self.assertTrue(v["syntax_mask"]["mask_ok"], v["syntax_mask"])
            # Every distractor is executable in the identical forced context and
            # misclassifies at least one independently keyed hidden example.
            for wrong in fc["wrong_next_decisions"]:
                with self.subTest(task=pid, alternative=wrong):
                    body = wrong + post.removeprefix(fc["correct_next_decision"])
                    symbol = p["helper_name"]
                    v = check(p, (pre + symbol + args + body).replace("{OP}", symbol), p["hidden_cases"], symbol)
                    self.assertEqual(v["status"], "fail", v)
                    self.assertGreater(v["runtime_helper_calls"], 0)

    def test_forced_result_is_used(self):
        # Preserve call count and type, neutralize its output at the first
        # decision. This catches a solver that merely makes a decorative call.
        neutral = {
            "quota_parts": "([0] * len(weights), [])",
            "triad_reading": "(0, 0)",
            "tile_matches": "0",
        }
        for p in FRESH_PROBLEMS:
            with self.subTest(task=p["problem_id"]):
                fc = FRESH_FORCED_CALL_SPECS[p["problem_id"]]
                name = p["helper_name"]
                lhs = fc["pre_call_code"].splitlines()[-1]
                mutant = (fc["pre_call_code"] + name + fc["forced_call_args"] + lhs +
                          neutral[name] + "\n" + fc["reference_post_call"].replace("{OP}", name))
                v = check(p, mutant, p["hidden_cases"], name)
                self.assertEqual(v["status"], "fail", v)
                self.assertGreater(v["runtime_helper_calls"], 0)
                self.assertEqual(v["first_failure"]["error_type"], "WrongAnswer", v)


if __name__ == "__main__":
    unittest.main()
