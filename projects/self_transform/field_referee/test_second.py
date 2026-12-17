"""Synthetic cases only. Run python3 -B test_second.py [--v15 PATH]."""
import argparse
import copy
import json
from pathlib import Path
import unittest

import score
import second
from test_score import TinyTokenizer


class Optional(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.repair = score.contract(V15)
        cls.actions = next(iter(cls.d.DESKS.values())).split()[:2]
        cls.action, cls.other = cls.actions
        cls.tok = TinyTokenizer()

    def setUp(self):
        self.roles = [f"r{j:02d}" for j in range(38)]
        self.book = self.repair.makebook([])
        self.fixture()

    def ids(self, fields):
        return self.tok.encode(self.action + "|" + fields).ids + [score.END]

    def fixture(self, text="oak pine", value="pine", base_role=38, count=38):
        self.cases = {self.d.key(9): (self.actions, text)}
        prefix = self.ids("r00=oak")[:-1]
        outputs = {j: self.ids("r00=oak|" + self.roles[j] + "=" + value) for j in range(count)}
        outputs[38] = prefix + [score.END]
        base = outputs[base_role]
        first = [dict(role=j, logp=-2., ids=self.ids(name + "=oak")) for j, name in enumerate(self.roles)]
        first[0]["ids"] = base
        self.panel = dict(event="panel", case=9, base=base, branches=first)
        branches = [dict(role=j, ids=ids, logp=-1.) for j, ids in reversed(list(outputs.items()))]
        self.event = dict(event="optional", case=9, base=base, prefix=prefix, branches=branches)

    def read(self, *events):
        body = "\n".join(json.dumps(x) for x in (dict(event="other"), *events)).encode()
        return second.predictions(body, self.d.key, self.tok, self.roles, self.cases,
                                  self.repair, self.book)[self.d.key(9)]

    def grade(self, *more):
        target = dict(action=self.action, args=[("r00", "oak"), *more])
        return second.grade(self.read(self.event, self.panel), target, self.roles)

    def test_stop_only_no_false_spoil(self):
        self.fixture("oak", count=0)
        a = self.grade()
        self.assertEqual((a["legal"], a["top2"], a["base_role"]), ([38], [38], 38))
        self.assertEqual((a["gold_full"], a["gold_top2"], a["opportunity"]), (1, 1, 0))
        self.assertEqual(a["direct"]["branches"], [0] * 38 + [1])
        self.assertEqual(a["direct"]["full"], dict(rescue=0, spoil=0, oracle=1))
        self.assertEqual(self.grade(("r01", "pine"))["gold_full"], 0)

    def test_budget_boundary_and_impossible_padding(self):
        limit = 48 - len(self.event["prefix"]) - 3 - len("pine")
        self.roles[-2:] = ["x" * limit, "y" * (limit + 1)]
        self.fixture(count=37)
        a = self.grade((self.roles[36], "pine"))
        self.assertEqual(a["legal"], list(range(37)) + [38])
        self.assertEqual((a["gold_full"], a["direct"]["full"]["rescue"]), (1, 1))
        b = self.grade((self.roles[37], "pine"))
        self.assertEqual((b["gold_full"], b["direct"]["branches"][37]), (0, 0))
        self.fixture(count=38)
        with self.assertRaises(ValueError):
            self.read(self.panel, self.event)

    def test_shortest_later_value_and_repeated_mentions(self):
        self.fixture(text="oak " + "b" * 40 + " oak", value="oak")
        a = self.grade(("r00", "oak"))
        self.assertEqual((a["top2"], a["direct"]["top2"]["rescue"]), ([0, 1], 1))
        self.assertEqual(self.grade(("unknown", "oak"))["gold_full"], 0)

    def test_stop_rank_and_domain_repair(self):
        self.fixture(base_role=5)
        self.event["branches"][0]["logp"] = -0.1
        self.book = self.repair.makebook([dict(action=self.other, text="pine", args=[("r02", "pine")])])
        a = self.grade()
        self.assertEqual((a["base_role"], a["top2"], a["gold_top2"]), (5, [38, 0], 1))
        self.assertEqual(a["direct"]["top2"]["rescue"], 1)
        b = self.grade(("r02", "pine"))
        self.assertEqual(b["corrected"]["branches"], [1] * 39)
        self.assertEqual(b["corrected"]["full"]["spoil"], 0)
        self.assertEqual(second.aggregate({0: a, 1: b})["opportunities"], 2)

    def test_require_both_streams_and_identical_bases(self):
        for events in ((self.panel,), (self.event,), (self.panel, self.event, self.event),
                       (self.panel, self.panel, self.event), (self.panel, dict(self.event, case="9")),
                       (self.panel, dict(self.event, base=self.ids("r00=oak|r03=pine"))),
                       (self.panel, dict(self.event, prefix=self.ids("r00=oak"))),
                       (self.panel, dict(self.event, branches=self.event["branches"][1:]))):
            with self.assertRaises(ValueError):
                self.read(*events)

    def test_reject_changes_to_prefix_branch_stop_and_score(self):
        for i, change in [(0, dict(ids=self.ids("r00=oak|r02=pine"))),
                          (-1, dict(ids=self.ids("r01=oak|r00=pine"))),
                          (-1, dict(ids=self.ids("r00=oak|r02=pine"))),
                          (-1, dict(logp=float("nan"))), (-1, dict(role=38))]:
            e = copy.deepcopy(self.event)
            e["branches"][i].update(change)
            with self.assertRaises(ValueError):
                self.read(self.panel, e)


V15 = score.V15
if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--v15", type=Path, default=V15)
    args, extra = cli.parse_known_args()
    V15 = args.v15
    unittest.main(argv=[__file__, *extra])
