import unittest

if __package__:
    from .pilot import PeriodicPredictor, Target, pack, run_pilot, score
else:
    from pilot import PeriodicPredictor, Target, pack, run_pilot, score


class FakeMedium:
    def __init__(self, proposals):
        self.proposals = iter(proposals)
        self.drafts = []
        self.commits = []

    def draft(self, payload, k, ticks, noise):
        self.drafts.append((payload, k, ticks, noise))
        return next(self.proposals)

    def commit(self, tokens):
        self.commits.append(tokens)


class PilotTests(unittest.TestCase):
    def setUp(self):
        self.target = Target("cycle", (1, 2, 3, 4))
        self.options = dict(ticks=16, noise=0.1, payload_symbols=4, k=4)

    def test_mismatch_discards_even_a_correct_later_symbol(self):
        medium = FakeMedium([[1, 9, 3, 4], [3, 4, 1, 2]])
        row = score(self.target, lambda: medium, reset=False, output_tokens=7, **self.options)
        self.assertEqual(medium.drafts, [(b"\x12\x34", 4, 16, 0.1), (b"\x34\x12", 4, 16, 0.1)])
        self.assertEqual(medium.commits, [[1, 2], [3, 4, 1, 2, 3]])
        self.assertEqual(row["output_hex"], "1234123")
        self.assertEqual(row["first_round_accepted"], 1)
        self.assertEqual(row["accepted_tokens"], 5)
        self.assertEqual(row["target_positions"], 10)
        self.assertEqual(row["committed_per_target_position"], 0.7)
        self.assertEqual(row["fallback_tokens"], 1)
        self.assertEqual(row["bonus_tokens"], 1)
        self.assertEqual(row["discarded_proposal_tokens"], 3)
        self.assertEqual(row["crossings"], {"payload": 2, "proposal": 2, "feedback": 2, "total": 6})
        self.assertEqual(row["bits"], {
            "payload": 32, "proposal": 32, "rollback_count": 6, "correction_or_bonus": 8,
            "feedback_padding": 0, "rollback_correction_total": 14, "total": 78,
        })
        self.assertEqual(row["bits_per_committed_token"]["total"], 78 / 7)

    def test_terminal_round_still_sends_full_proposal_and_feedback(self):
        medium = FakeMedium([[1, 2, 9, 9]])
        row = score(self.target, lambda: medium, reset=False, output_tokens=2, **self.options)
        self.assertEqual(medium.commits, [[1, 2]])
        self.assertEqual(row["accepted_tokens"], 2)
        self.assertEqual(row["fallback_tokens"], 0)
        self.assertEqual(row["bonus_tokens"], 0)
        self.assertEqual(row["bits"]["proposal"], 16)
        self.assertEqual(row["bits"]["feedback_padding"], 4)

    def test_reset_reconstructs_medium_and_commits_fallback(self):
        mediums = []

        def factory():
            medium = FakeMedium([[0, 0, 0, 0]])
            mediums.append(medium)
            return medium

        row = score(self.target, factory, reset=True, output_tokens=3, **self.options)
        self.assertTrue(row["exact_output"])
        self.assertEqual(row["accepted_tokens"], 0)
        self.assertEqual(row["fallback_tokens"], 3)
        self.assertEqual([medium.commits for medium in mediums], [[[1]], [[2]], [[3]]])

    def test_persistent_history_and_payload_reconstruct_prefix_without_overlap(self):
        target = Target("cycle_16", tuple(range(16)))
        medium = FakeMedium([[0, 1, 2, 3], [5, 6, 7, 8]])
        row = score(target, lambda: medium, reset=False, output_tokens=7, **self.options)
        self.assertEqual(medium.commits, [[12, 13, 14, 15, 0], [1, 2]])
        payloads = [payload for payload, *_ in medium.drafts]
        self.assertEqual(payloads, [b"\xcd\xef", b"\x12\x34"])
        second_context = medium.commits[0] + [1, 2, 3, 4]
        self.assertEqual(second_context, target.replay(21)[12:])
        self.assertEqual(row["output_hex"], "0123456")

    def test_malformed_proposals_are_rejected_before_commit(self):
        for proposal in ([1], [1, 2, 3, 16], [True, 2, 3, 4]):
            with self.subTest(proposal=proposal):
                medium = FakeMedium([proposal])
                with self.assertRaises(ValueError):
                    score(self.target, lambda: medium, reset=False, output_tokens=2, **self.options)
                self.assertEqual(medium.commits, [])

    def test_periodic_predictor_continues_the_shortest_consistent_period(self):
        payload = pack([5, 9, 2, 5, 9, 2, 5, 9])
        self.assertEqual(payload, b"\x59\x25\x92\x59")
        self.assertEqual(PeriodicPredictor().draft(payload, 5, 0, 0), [2, 5, 9, 2, 5])

    def test_replay_checks_previous_output_every_round(self):
        base = self.target

        class ChangingTarget:
            name = base.name

            def replay(self, length):
                tokens = base.replay(length)
                if length > 21:
                    tokens[16] = 0
                return tokens

        medium = FakeMedium([[1, 2, 3, 4], [2, 3, 4, 1]])
        with self.assertRaisesRegex(ValueError, "round diverged"):
            score(ChangingTarget(), lambda: medium, reset=False, output_tokens=7, **self.options)
        self.assertEqual(medium.commits, [[1, 2, 3, 4, 1]])

    def test_matrix_holds_seed_and_first_payload_fixed(self):
        class FakePeriodic(PeriodicPredictor):
            def __init__(self, seed):
                super().__init__()
                self.seed = seed

            def draft(self, payload, k, ticks, noise):
                if self.seed != 42:
                    raise AssertionError("medium seed changed during the sweep")
                return super().draft(payload, k, ticks, noise)

        rows = run_pilot(
            FakePeriodic, seed=42, output_tokens=3, history_symbols=32, max_period=16,
        )["results"]
        self.assertEqual(len(rows), 4 * 3 * 3 * 2 * (1 + 2 * 6))
        self.assertTrue(all(row["exact_output"] for row in rows))
        self.assertTrue(all(row.get("crossings_saved_vs_digital", 0) == 0 for row in rows))
        first_round = {
            row["first_round_accepted"] for row in rows
            if row["target"] == "period_16" and row["payload_symbols"] == row["k"] == 16
        }
        self.assertEqual(first_round, {3})


if __name__ == "__main__":
    unittest.main()
