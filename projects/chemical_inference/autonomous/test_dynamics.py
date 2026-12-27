"""Development checks for the CPU surrogate. Run with stdlib unittest."""

import unittest

if __package__:
    from .dynamics import CONTEXT_SYMBOLS, TICK_BUDGETS, Medium
else:
    from dynamics import CONTEXT_SYMBOLS, TICK_BUDGETS, Medium


DEVELOPMENT_CYCLES = (
    ((9, 9, 2, 15), 2),
    ((12, 0, 12, 5, 3, 3, 14, 1), 3),
    ((15, 1, 12, 4, 1, 9, 2, 8, 8, 3, 11, 0, 10, 5, 13, 6), 5),
)


def pack(symbols: list[int]) -> bytes:
    return bytes(
        (symbols[index] << 4) | symbols[index + 1]
        for index in range(0, len(symbols), 2)
    )


class TestMedium(unittest.TestCase):
    def test_payload_order_and_empty_context(self):
        medium = Medium(6)
        self.assertEqual(medium.draft(b"", 3, 1, 0), [0, 0, 0])
        self.assertEqual(medium.draft(b"\xA2", 3, 1, 0), [2, 2, 2])
        self.assertEqual(medium.draft(b"\xA2", 0, 1, 0), [])
        self.assertEqual(medium.draft(b"", 3, 1, 0), [0, 0, 0])

    def test_tick_sweep_on_arbitrary_cycles(self):
        for cycle, phase in DEVELOPMENT_CYCLES:
            stream = list((cycle * 14)[phase:])
            payload = pack(stream[:CONTEXT_SYMBOLS])
            expected = stream[CONTEXT_SYMBOLS : CONTEXT_SYMBOLS + 8]
            medium = Medium(6)
            with self.subTest(period=len(cycle)):
                self.assertNotEqual(medium.draft(payload, 8, 1, 0), expected)
                for ticks in TICK_BUDGETS:
                    with self.subTest(ticks=ticks):
                        draft = medium.draft(payload, 8, ticks, 0)
                        self.assertEqual(len(draft), 8)
                        self.assertTrue(all(0 <= token <= 15 for token in draft))
                        if ticks >= 16:
                            self.assertEqual(draft, expected)

    def test_other_period(self):
        stream = [4, 0, 4, 5, 11] * 9
        self.assertEqual(
            Medium(6).draft(pack(stream[:32]), 8, 64, 0), stream[32:40]
        )

    def test_persistent_and_reset_with_same_payload(self):
        cycle, _ = DEVELOPMENT_CYCLES[-1]
        stream = list(cycle * 3)
        payload = pack(stream[30:32])
        medium = Medium(6)
        medium.commit(stream[:30])
        self.assertEqual(medium.draft(payload, 8, 64, 0), stream[32:40])
        self.assertEqual(Medium(6).draft(payload, 8, 64, 0), [cycle[-1]] * 8)
        self.assertEqual(
            medium.draft(payload, 8, 64, 0),
            Medium(6).draft(pack(stream[:32]), 8, 64, 0),
        )

    def test_rejection_replays_actual_ids(self):
        stream = ([1, 1, 1, 2] * 14)[2:]
        medium = Medium(6)
        medium.commit(stream[:32])
        proposal = medium.draft(b"", 8, 1, 0)
        self.assertEqual(proposal[0], stream[32])
        self.assertNotEqual(proposal[1], stream[33])
        medium.draft(b"\x33", 8, 1024, 2.0)
        medium.commit(stream[32:34])

        replay = Medium(6)
        replay.commit(stream[:34])
        for ticks in TICK_BUDGETS:
            with self.subTest(ticks=ticks):
                self.assertEqual(
                    medium.draft(b"", 8, ticks, 0.5),
                    replay.draft(b"", 8, ticks, 0.5),
                )
        self.assertEqual(medium.draft(b"", 8, 64, 0), stream[34:42])

    def test_noise_is_seeded_and_bounded_readout(self):
        payload = bytes(range(16))
        results = set()
        for seed in range(8):
            medium = Medium(seed)
            draft = medium.draft(payload, 16, 1024, 3.0)
            self.assertEqual(draft, medium.draft(payload, 16, 1024, 3.0))
            self.assertTrue(all(0 <= token <= 15 for token in draft))
            results.add(tuple(draft))
        self.assertGreater(len(results), 1)

    def test_history_is_bounded_and_invalid_commit_is_atomic(self):
        cycle, _ = DEVELOPMENT_CYCLES[-1]
        prefix = [5] * 128 + list(cycle * 2)
        medium = Medium(6)
        medium.commit(prefix[:100])
        medium.commit(prefix[100:])
        with self.assertRaises(ValueError):
            medium.commit([1, 16])
        with self.assertRaises(ValueError):
            medium.commit([1, True])
        replay = Medium(6)
        replay.commit(prefix[-CONTEXT_SYMBOLS:])
        self.assertEqual(medium.draft(b"", 8, 64, 0), replay.draft(b"", 8, 64, 0))
        self.assertEqual(
            Medium(6).draft(pack(prefix), 8, 64, 0), list(cycle[:8])
        )


if __name__ == "__main__":
    unittest.main()
