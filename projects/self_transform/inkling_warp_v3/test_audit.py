import unittest

from audit import audit, rows


class CheckAudit(unittest.TestCase):
    def setUp(self):
        self.data = rows("result.jsonl")

    def row(self, kind, **where):
        return next(
            r
            for r in reversed(self.data)
            if r["type"] == kind and all(r[k] == v for k, v in where.items())
        )

    def test_unsafe_order(self):
        self.row("move", path="cold-off")["order"] = [22]
        self.assertRaises(AssertionError, audit, self.data)

    def test_regeneration_drift(self):
        self.row("move", path="cold-off")["factors"][0] = "x"
        self.assertRaises(AssertionError, audit, self.data)

    def test_bad_view(self):
        self.row("move", path="resident-off")["hashes"][1]["gpu"] = "x"
        self.assertRaises(AssertionError, audit, self.data)

    def test_duplicate(self):
        a = self.row("answer", arm="edit")
        a["id"] = "iw2-retention-08"
        self.assertRaises(AssertionError, audit, self.data)

    def test_no_reset(self):
        self.row("complete")["text"] += "!"
        self.assertRaises(AssertionError, audit, self.data)

    def test_strict_clock(self):
        for r in self.data:
            if r["type"] == "switch" and r["path"] == "cold-off":
                r["ms"] = 2999.999
        self.assertTrue(audit(self.data)["gates"]["undo_time"])
        self.row("switch", path="cold-off")["ms"] = 3000
        self.assertFalse(audit(self.data)["gates"]["undo_time"])
