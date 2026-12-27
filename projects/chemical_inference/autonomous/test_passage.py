import json
import unittest
from pathlib import Path

if __package__:
    from .passage import ceiling, fp16_bytes, report
else:
    from passage import ceiling, fp16_bytes, report


class Passage(unittest.TestCase):
    def test_first_miss_and_bonus(self):
        self.assertEqual(ceiling([9, 4, 4], {4}, 2), 1)
        self.assertEqual(ceiling([4, 9, 4], {4}, 2), 2)
        self.assertEqual(ceiling([4, 4, 9], {4}, 2), 3)
        with self.assertRaises(ValueError):
            ceiling([4, 4], {4}, 2)

    def test_storage(self):
        self.assertEqual(fp16_bytes(3, 10), 600)
        self.assertEqual(fp16_bytes(3, 10, 2), 144)
        with self.assertRaises(ValueError):
            fp16_bytes(3, 10, 0)

    def test_raw_greedy_trace(self):
        data = json.loads(Path(__file__).with_name("traces.json").read_text())
        result = report(data)
        expected = [2, 1, 2, 2, 1, 3, 2, 1]
        for length in (32, 64):
            self.assertEqual(result[length]["top64"]["committed_ceiling"], expected)
            self.assertEqual(result[length]["top64_plus_prompt"]["committed_ceiling"],
                             expected[:6] + [length + 1] * 2)
