import unittest

from methods import event_key, eligible_delay, rejection_flag


class SyntheticFixture(unittest.TestCase):
    def test_event_key(self):
        def key(text, time=1):
            return event_key("test-client", "fictional-session", time, "user", text)
        self.assertEqual(key("  Scope\n\t changed  "), key("Scope changed"))
        self.assertNotEqual(key("Scope changed"), key("scope changed"))
        self.assertNotEqual(key("Scope changed"), key("Scope changed."))
        self.assertNotEqual(key("Scope changed"), key("Scope changed", 2))

    def test_report_time_boundaries(self):
        commit = 1_000_000
        self.assertTrue(eligible_delay(commit - 120_000, commit))
        self.assertFalse(eligible_delay(commit - 120_001, commit))
        self.assertTrue(eligible_delay(commit + 259_200_000, commit))
        self.assertFalse(eligible_delay(commit + 259_200_001, commit))

    def test_phrase_flag_is_not_attribution(self):
        self.assertTrue(rejection_flag("You misunderstood the widget's edge case."))
        self.assertTrue(rejection_flag('Pasted example: "That is not what I wanted."'))
        self.assertFalse(rejection_flag("Move the widget to the left column."))


if __name__ == "__main__":
    unittest.main()
