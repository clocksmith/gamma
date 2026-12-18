"""Exercise control flow with short deterministic digests, no model and only public teaching text."""
from contextlib import redirect_stdout
from hashlib import sha256
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from audit import events, summarize, trace
from common import compact
from prepare import assemble
from protocol import Book, load
from session import session


def play(root, phase):
    assemble(root, phase)
    data = root/phase
    out = data/'out'
    out.mkdir()

    def simulate(ids):
        a = sha256(bytes(ids)).digest()
        return a, a[::-1], float(a[0]-128)

    prior = None if phase == 'live' else load(data/'answers.json')
    with redirect_stdout(io.StringIO()):
        result = session(out, load(data/'jobs.json'), load(data/'work.json'),
                         lambda text: list(sha256(text.encode()).digest()), simulate, prior)
    return result


class Isolation(unittest.TestCase):
    def test_replay(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            for phase, calls in [('live', 99), ('cold', 39)]:
                actual = play(root, phase)
                self.assertEqual(actual['calls'], calls)
                self.assertTrue(actual['removed_all'] and actual['denied'])
            result = summarize(root, validate=False)
            self.assertEqual(len(result['visible_tokens']), 11)
            self.assertEqual(len(result['interventions']), 20)
            self.assertTrue(result['reduced_bytes'] < result['retained_bytes'])
            path = root/'live/out/events.jsonl'
            rows = events(path)
            first = next(r for r in rows if r['kind'] == 'undo')
            first['during']['ids'] = '0'*64
            path.write_text(''.join(map(compact, rows)))
            with self.assertRaises(ValueError):
                trace(root/'live')

    def test_wrong_restore_and_valid_rewind(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            assemble(root, 'live')
            store = Book(root/'mem', load(root/'live/jobs.json'), 6)
            all_before = store.snapshot()
            j, k = list(all_before)[:2]
            revision, payload = store.drop(j, 2)
            self.assertEqual(len(store.read(j)), 5)
            with self.assertRaises(ValueError):
                store.replace(j, all_before[j], payload)
            with self.assertRaises(ValueError):
                store.replace(k, all_before[k], payload)
            store.replace(j, revision, payload)
            self.assertEqual(store.snapshot(), all_before)
            store.clear()
            with self.assertRaises(ValueError):
                store.read(j)

    def test_immutable_conversation(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            assemble(root, 'live')
            data = root/'live'
            out = data/'out'
            out.mkdir()
            shared = bytearray(b'fixed')
            def damage(ids):
                shared[0] ^= 1
                return shared, b'logits', 1.
            with redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, 'changed conversation'):
                session(out, load(data/'jobs.json'), load(data/'work.json'), lambda _: [1], damage)


if __name__ == '__main__':
    unittest.main()
