"""Dry replay with synthetic hidden values and the previous public votes. No model required."""

from contextlib import redirect_stdout
from hashlib import sha256
import io
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from inputs import BASE, HERE, PRIOR, choose, inputs, prepare, read, records
from stage import sources
from common import compact
from verify import original, trace, SOURCE

SIMULATE = """
import json
from pathlib import Path
import sys
from session import session
from protocol import Book, load
from hashlib import sha256

data = Path(sys.argv[1])
out = data/'out'
out.mkdir()
jobs = load(data/'jobs.json')
work = load(data/'work.json')
prior = json.loads(sys.stdin.read())

def encode(text):
    key = sha256(text.encode()).hexdigest()
    n = prior.get(key, [10])[0]
    return list(bytes.fromhex(key))[:n] + [0]*max(0, n - 32)

def forward(ids):
    buf = bytes(ids)
    gap = prior.get(buf[:32].hex(), [0, 1.])[1]
    return buf, buf[::-1], gap

cold = data.name == 'cold'
replies = load(data/'answers.json') if cold else None
result = session(out, jobs, work, encode, forward, replies)
assert result['removed_all'] and result['denied']
book = Book(out/'store', jobs, int(not cold))
j = next(iter(jobs))
for index in ([0,1] if cold else [1]):
    try:
        book.drop(j, index)
    except ValueError:
        pass
    else:
        raise AssertionError('invalid position')
"""


class Toggle(unittest.TestCase):
    def test_choice(self):
        chosen, policy, plain, probes = inputs()
        signs = {
            r["id"]: (plain[r["id"]] > 0)
            != (probes[r["id"], (policy[r["id"][:3]]["AB"],)] > 0)
            for r in read(BASE / "requests.json")
        }
        self.assertEqual(sum(signs.values()), 36)
        self.assertEqual(sum(signs[r["id"]] for r in chosen), 17)
        questions = read(BASE / "requests.json")
        # With no sign changes the first later request must be taken for every job.
        fallback = {
            (r["id"], (policy[r["id"][:3]]["AB"],)): plain[r["id"]] for r in questions
        }
        self.assertEqual(
            choose(questions, policy, plain, fallback), (questions[:20], 0)
        )

    def test_rebuild_and_reject_damage(self):
        with TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            root = Path(tmp)
            sources(root)
            prior = original()
            fake = compact(
                {r["prompt_sha"]: [r["tokens"], r["gap"]] for r in prior.values()}
            )
            runs = []
            for phase in ("live", "cold"):
                prepare(root, phase)
                subprocess.run(
                    [sys.executable, "-B", "-c", SIMULATE, phase],
                    cwd=root,
                    input=fake,
                    text=True,
                    check=True,
                    stdout=subprocess.DEVNULL,
                )
                runs.append(trace(root / phase, prior))
            for field in ("chats", "probes", "empty"):
                self.assertEqual(runs[0][field], runs[1][field])
            cmd = [
                sys.executable,
                "-I",
                "-B",
                HERE / "independent.py",
                BASE / "support.json",
                BASE / "requests.json",
                BASE / "policy.json",
                PRIOR,
                BASE / "out/probes.jsonl",
                SOURCE / "test.json",
                root / "live/out/events.jsonl",
                root / "cold/out/events.jsonl",
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
            path = root / "live/out/events.jsonl"
            events = records(path)
            entry = next(r for r in events if r["kind"] == "undo")
            entry["during"]["hidden"] = "a" * 64
            path.write_text("".join(map(compact, events)))
            with self.assertRaisesRegex(ValueError, "visible chat"):
                trace(root / "live", prior)
            entry["during"] = entry["before"]
            entry["active"] = entry["restored"]
            path.write_text("".join(map(compact, events)))
            with self.assertRaisesRegex(ValueError, "active files"):
                trace(root / "live", prior)
            first = next(r for r in events if r["kind"] == "full")
            first["state"]["gap"] += 0.01
            path.write_text("".join(map(compact, events)))
            with self.assertRaisesRegex(ValueError, "original measurement"):
                trace(root / "live", prior)
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)


if __name__ == "__main__":
    unittest.main()
