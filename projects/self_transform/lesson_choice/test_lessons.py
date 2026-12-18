import unittest

from lessons import by_job, decide, decode, fit_strategies, nearest, options, routes, serialize, series


def fixture(job, mixed=True):
    return [dict(id=f'{job}-{i+1:02d}', item='signal ' + str(i % 3), gap=1.,
                 label='No' if i == 4 and mixed else 'Yes') for i in range(6)]


class Memory(unittest.TestCase):
    def test_latest_with_pair(self):
        data = fixture('j08')
        choices, x = options(data)
        self.assertEqual(choices, {'last': 'j08-06', 'correction': 'j08-05', 'confirmation': 'j08-06'})
        self.assertEqual(x[:2], [1/6, 4/6])
        self.assertEqual(nearest(data, 'Signal, 1!'), 'j08-05')
        self.assertEqual(nearest(data, 'different'), 'j08-06')
        self.assertEqual(routes(data, {'item': 'signal 0'}, True)['nearest'], ('j08-04',))

    def test_no_pair(self):
        jobs = by_job(series('teaching'))
        files = {j: fixture(j, False) for j in jobs}
        counts = {j: dict(confirmation=2, correction=2) for j in jobs}
        model = fit_strategies(files, counts)
        self.assertTrue(all(v['weights'] is None for v in model.values()))
        self.assertEqual(len(set(options(files[next(iter(jobs))])[0].values())), 1)
        self.assertEqual(set(decide({'j08': fixture('j08')}, model)['j08'].values()), {'j08-06'})

    def test_separate_experience(self):
        jobs = by_job(series('teaching'))
        files = {j: fixture(j) for j in jobs}
        counts = {j: dict(confirmation=2 if i < 8 else 4, correction=3) for i, j in enumerate(jobs)}
        model = fit_strategies(files, counts)
        out = decide({'j08': fixture('j08')}, model)['j08']
        self.assertEqual(out, {'A': 'j08-05', 'B': 'j08-06', 'AB': 'j08-06'})

    def test_protection(self):
        data = fixture('j08')
        packed = serialize(data, ['j08-05'])
        self.assertNotIn('gap', decode(packed, 'j08')[0])
        with self.assertRaises(ValueError):
            decode(packed, 'j12')
        with self.assertRaises(ValueError):
            serialize(data, ['j12-04'])
