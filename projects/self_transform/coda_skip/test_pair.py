"""Exercise both decision locks and the independent scorer on invented measurements."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from panel import order, JOBS
from common import compact, write
from compare import compute, schedule
from route_pair import ARMS, choices, decide, replies, grade, subset


def fixture(root, model):
    (root / "local").mkdir()
    (root / "peer").mkdir()
    (root / "author").mkdir()
    labels = {}
    batches = []
    calls = []

    def local(r):
        g = float(r["gap"])
        return (
            dict(
                **r,
                C=[g * 2.0, g * 0.9, g],
                tokens=8,
                tap_bytes=288,
                prompt_sha="test",
                render_ns=0,
                C_ns=0,
            ),
            g + 1.0,
            g - 0.7,
        )

    for i, names in enumerate(order()):
        batch = []
        for j, rid in enumerate(names):
            labels[rid[:-1]] = "Yes" if int(rid[-3:-1]) % 3 == 0 else "No"
            batch.append(dict(id=rid, gap=((i + 3 * j) % 9) - 4.0))
            q = 0.75 if (i + 7 * j) % 5 else 0.125
            calls.append(dict(id=rid, yes=q, vote=int(q > 0.5), pair=[1 - q, q]))
        for method in schedule(i):
            info = compute(batch, method, model["ask"]["D"], local, lambda x: x)
            batches.append(dict(index=i, result=info))
    (root / "local/batches.jsonl").write_text("".join(map(compact, batches)))
    (root / "peer/calls.jsonl").write_text("".join(map(compact, calls)))
    write(root / "author/labels.json", labels)
    selected = choices(root, model)
    write(root / "choices.json", selected)
    bound = replies(root, model)
    (root / "decisions.jsonl").write_text("".join(map(compact, bound)))
    return selected, calls


class Decisions(unittest.TestCase):
    def test_end_to_end(self):
        with TemporaryDirectory() as d:
            path = Path(d)
            selected, calls = fixture(path, subset())
            out = grade(path, subset())
            self.assertEqual(len(out["scores"]), 10)
            self.assertEqual(out["scores"]["canonical"]["consistent"], 240)
            self.assertEqual(out["scores"]["canonical_A"]["correct"], 2 * out["scores"]["A"]["positive"])
            self.assertEqual(set(out["comparisons"]["A"]["by_job"]), set(JOBS))
            for method in ARMS:
                self.assertEqual(out["referrals"][method]["both"]["calls"], 120)
            with (path / "decisions.jsonl").open("a") as stream:
                stream.write(compact(selected[0]))
            with self.assertRaises(ValueError):
                grade(path, subset())

    def test_only_selected_replies_visible(self):
        with TemporaryDirectory() as d:
            p = Path(d)
            model = subset()
            selected, calls = fixture(p, model)
            available = {r["id"]: r for r in calls}
            for arm in ARMS:
                limited = deepcopy(selected)
                for q in limited:
                    q["selected"] = {arm: q["selected"][arm]}
                allowed = {q["id"]: available[q["id"]] for q in limited if q["selected"][arm]}
                out = decide(limited, model, allowed.pop)
                self.assertFalse(allowed)
                self.assertEqual(sum(bool(q["accept"]) for q in out), 120)


class Timing(unittest.TestCase):
    def test_speed_screen(self):
        from ledger import speed

        def batch(t):
            return dict(
                batch_ns=t,
                local_ns=100,
                first_ns=t - 130,
                second_ns=30,
                first={k: 2 for k in range(20)},
                retained_bytes=30,
            )

        # Both schedule strata must benefit. A win in aggregate can fail the screen.
        pairs = [(batch(200), batch(180)) for _ in range(24)]
        self.assertTrue(speed(pairs)["shortcut"])
        pairs[0][1]["batch_ns"] += 240
        self.assertFalse(speed(pairs)["shortcut"])
        self.assertFalse(speed([(batch(200), batch(191)) for _ in range(24)])["shortcut"])
        self.assertTrue(speed([(batch(200), batch(190)) for _ in range(24)])["shortcut"])
