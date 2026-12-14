import unittest

from generation import ASSISTANT, DONE, END, TEXT, THINK, TOOL, action, run_turn


class Chars:
    def encode(self, entry, add_special_tokens=False):
        return type("Encoded", (), {"ids": [900] if entry == DONE else list(map(ord, entry))})

    def decode(self, ids, skip_special_tokens=False):
        return "".join(DONE if x == 900 else chr(x) for x in ids)


class GenerationTest(unittest.TestCase):
    def test_thought_boundary_does_not_stop_generation(self):
        output = THINK + "check state" + END + ASSISTANT + TEXT + "I should stop." + END
        tokens = list(map(ord, output)) + [900]
        seen = []

        def next_token(prefix):
            self.assertEqual(prefix, [40] + tokens[:len(seen)])
            seen.append(prefix)
            return tokens[len(seen) - 1]

        got, text, done = run_turn(Chars(), "(", next_token)
        self.assertEqual(got, tokens)
        self.assertEqual(action(text, done), ("text", "I should stop."))

    def test_diagnostic_pivot_is_parseable(self):
        reply = ('inspect_status' + TOOL + '{"name":"inspect_status","args":{}}' + END + DONE)
        self.assertEqual(action(reply, True), ("tool", {"name": "inspect_status", "args": {}}))

    def test_cutoff_and_unclosed_thought_fail(self):
        _, text, done = run_turn(Chars(), "(", lambda _: 65, max_tokens=4)
        self.assertFalse(done)
        self.assertEqual(text, "AAAA")
        with self.assertRaises(ValueError):
            action(text, done)
        with self.assertRaises(ValueError):
            action(THINK + "unfinished" + DONE, True)
        with self.assertRaises(ValueError):
            action("inspect_status" + TOOL + '{"name":"mismatch","args":{}}' + END + DONE, True)


if __name__ == "__main__":
    unittest.main()
