from collections import Counter
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('trained_make', Path(__file__).with_name('make.py'))
trained = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trained)


class Draw(unittest.TestCase):
    def test_grid_is_balanced_familiar_and_new(self):
        old, _ = trained.first.draw('old')
        used = {trained.body(r) for r in old}
        rows, key = trained.draw('test', used)
        self.assertEqual((len(rows), len(key), len({trained.body(r) for r in rows})), (240, 240, 240))
        self.assertEqual({r['id'] for r in rows}, set(key))
        self.assertFalse(used & {trained.body(r) for r in rows})
        self.assertFalse(any(v['new'] for v in key.values()))
        self.assertEqual(set(Counter(r['id'].rsplit('-', 1)[0] for r in rows).values()), {2})
        self.assertEqual(set(Counter(r['id'].split('-')[0] for r in rows).values()), {40})

    def test_a_grid_that_repeats_a_question_is_dropped(self):
        rows, _ = trained.draw('test', set())
        again, _ = trained.draw('test', {trained.body(rows[0])})
        self.assertNotIn(trained.body(rows[0]), {trained.body(r) for r in again})


if __name__ == '__main__':
    unittest.main()
