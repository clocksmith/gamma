"""Synthetic panels only. Run python3 -B test_score.py [--v15 PATH]."""
import argparse
import copy
import json
from pathlib import Path
from types import SimpleNamespace
import unittest

import score


class TinyTokenizer:
    symbols = {"|": score.BAR, "=": score.EQ}
    reverse = {score.BAR: "|", score.EQ: "=", 999: "o"}

    def encode(self, text, add_special_tokens=False):
        return SimpleNamespace(ids=[self.symbols.get(c, 1000 + ord(c)) for c in text])

    def decode(self, ids, skip_special_tokens=False):
        return "".join(self.reverse.get(i, chr(max(0, i - 1000))) for i in ids)


class Panels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.repair = score.contract(V15)
        cls.actions = next(iter(cls.d.DESKS.values())).split()[:2]
        cls.action, cls.other = cls.actions
        cls.roles = [f"r{j:02d}" for j in range(38)]
        cls.tok = TinyTokenizer()
        cls.cases = {cls.d.key(7): (cls.actions, "oak pine")}
        cls.book = cls.repair.makebook([dict(action=cls.other, text="oak pine", args=[("r02", "pine")])])

    def ids(self, fields, action=None):
        return self.tok.encode((action or self.action) + "|" + fields).ids + [score.END]

    def setUp(self):
        branches = [dict(role=j, logp=-2., ids=self.ids(role + "=oak"))
                    for j, role in reversed(list(enumerate(self.roles)))]
        self.event = dict(event="panel", case=7, base=self.ids("r05=oak"), branches=branches)

    def read(self, *events):
        body = "\n".join(json.dumps(x) for x in (dict(event="other"), *events)).encode()
        return score.predictions(body, self.d.key, self.tok, self.roles, self.cases,
                                 self.repair, self.book)[self.d.key(7)]

    def grade(self, role, more=(), action=None):
        target = dict(action=action or self.action, args=[(role, "oak"), *more])
        return score.grade(self.read(self.event), target, self.roles)

    def test_split_preserves_case_types_and_halves_each_desk(self):
        tasks = {i: {"dev": {"near": [{"case": c} for c in seq]}}
                 for i, seq in enumerate(([1, 2, "1", "2"], [10, 20]))}
        chosen = score.sample(tasks, self.d.key)
        expected = [sorted(seq, key=lambda c: self.d.key(["referee-1017", c]))[:len(seq)//2]
                    for seq in ([1, 2, "1", "2"], [10, 20])]
        self.assertEqual(set(chosen), {self.d.key(c) for group in expected for c in group})

    def test_ties_fallback_and_domain_repair(self):
        a = self.grade("r01")
        self.assertEqual((a["base_role"], a["top2"]), (5, [0, 1]))
        self.assertEqual(a["direct"]["top2"], dict(rescue=1, spoil=0, oracle=1))
        self.assertEqual(a["corrected"]["full"]["oracle"], 0)
        b = self.grade("r05", [("r02", "pine")])
        self.assertEqual(b["corrected"]["top2"], dict(rescue=0, spoil=1, oracle=1))
        self.assertEqual(b["corrected"]["branches"], [int(i == 5) for i in range(38)])
        c = self.grade("r01", [("r02", "pine")])
        self.assertEqual(c["corrected"]["top2"]["rescue"], 1)
        sums = score.aggregate({0: a, 1: b, 2: c})
        self.assertEqual((sums["action"], sums["gold_full"], sums["gold_top2"]), (3, 3, 2))
        self.assertEqual(sums["corrected"]["top2"], dict(rescue=1, spoil=1, oracle=2))

    def test_cover_is_independent_of_action_and_exact(self):
        self.event["branches"][0]["logp"] = -1
        row = self.grade("r37", action=self.other)
        self.assertEqual((row["top2"], row["gold_top2"], row["action"]), ([37, 0], 1, 0))
        self.assertEqual(sum(row["direct"]["branches"]), 0)
        self.assertEqual(self.grade("unknown")["gold_full"], 0)
        self.assertEqual(self.grade("r03")["direct"]["full"]["rescue"], 1)
        self.assertEqual(self.grade("r03")["direct"]["top2"]["rescue"], 0)

    def test_gaplabel_renames_all_branches(self):
        self.book = self.repair.makebook([dict(action=self.other, text="oak", args=[("r03", "oak")])])
        self.assertEqual(self.grade("r03")["corrected"]["branches"], [1] * 38)

    def test_reject_bad_panels(self):
        for events in ((), (self.event, self.event), (dict(self.event, case="7"),),
                       (dict(self.event, branches=self.event["branches"][:-1]),),
                       (dict(self.event, base=self.ids("r05=pine")),)):
            with self.assertRaises(ValueError):
                self.read(*events)
        for change in (dict(role=0), dict(role=True), dict(role=38), dict(logp=float("nan")),
                       dict(logp=float("-inf")), dict(logp=1), dict(ids=self.ids("r36=oak")),
                       dict(ids=self.ids("r37=oak", self.other))):
            bad = copy.deepcopy(self.event)
            bad["branches"][0].update(change)
            with self.assertRaises(ValueError):
                self.read(bad)

    def test_complete_token_grammar(self):
        def parse(ids):
            return score.parse(ids, self.actions, self.roles, "oak pine oak", self.tok, self.repair)

        self.assertEqual(len(parse(self.ids("r00=oak|r01=oak"))[1]), 2)
        bad = [self.ids("r00=oak")[:-1], self.ids("r00=oak") + [score.END],
               self.ids("r00=oak", "elsewhere"), self.ids("r00=oak|r01=oak|r02=oak"),
               self.ids("r00=oak oak"), self.ids("r00= pine"), self.ids("r99=oak"),
               self.ids("r00=" + "x" * 48), self.ids("r00=oak=")]
        alias = self.ids("r00=oak")
        alias[-4] = 999
        for ids in bad + [alias]:
            with self.assertRaises((ValueError, AssertionError)):
                parse(ids)


V15 = score.V15
if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--v15", type=Path, default=V15)
    args, extra = cli.parse_known_args()
    V15 = args.v15
    unittest.main(argv=[__file__, *extra])
