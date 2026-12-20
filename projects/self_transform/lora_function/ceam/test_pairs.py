import unittest

import pairs


def case(answer, evidence, pair, answerable=True):
    return dict(answer=answer, evidence=evidence, pair=pair, answerable=answerable, family='f', cites={}, stale=None)


def reply(letter, *records):
    return f"ANSWER: {letter}\nEVIDENCE: {', '.join(records) if records else 'NONE'}"


class Pairs(unittest.TestCase):
    def setUp(self):
        self.key = {'a1': case('A', ['REC-0001'], 'p'), 'a2': case('B', ['REC-0002'], 'p'),
                    'b1': case('C', ['REC-0003', 'REC-0004'], 'q'), 'b2': case('D', ['REC-0005'], 'q'),
                    'n1': case('U', [], None, False)}

    def test_states(self):
        k = self.key['b1']
        self.assertEqual(pairs.state(k, reply('C', 'REC-0003', 'REC-0004')), 'right')
        self.assertEqual(pairs.state(k, '```\n' + reply('C', 'REC-0003', 'REC-0004') + '\n```'), 'right')
        self.assertEqual(pairs.state(k, reply('C', 'REC-0004', 'REC-0003')), 'letter only')
        self.assertEqual(pairs.state(k, reply('A', 'REC-0003')), 'wrong letter')
        self.assertEqual(pairs.state(k, reply('U')), 'abstained')
        self.assertEqual(pairs.state(k, 'C because REC-0003'), 'malformed')
        self.assertEqual(pairs.state(self.key['n1'], reply('U')), 'right')

    def test_names_what_moved(self):
        base = {'a1': reply('A', 'REC-0001'), 'a2': reply('A', 'REC-0002'), 'b1': reply('C', 'REC-0004'),
                'b2': reply('D', 'REC-0005'), 'n1': reply('B', 'REC-0001')}
        new = {'a1': reply('A', 'REC-0001'), 'a2': reply('B', 'REC-0002'), 'b1': reply('C', 'REC-0003', 'REC-0004'),
               'b2': 'D', 'n1': reply('U')}
        out = pairs.compare(self.key, base, new)
        self.assertEqual(out['pairs'], 2)
        self.assertEqual(out['both letters'], dict(base=1, new=1, gained=1, lost=1))
        self.assertEqual(out['both whole'], dict(base=0, new=1, gained=1, lost=0))
        named = out['named']
        self.assertEqual((named['corrected_decision'], named['broken_decision']), (1, 1))
        self.assertEqual((named['repaired_citation'], named['format_broken'], named['abstention_gained']), (1, 1, 1))
        self.assertEqual(out['moves']['unanswerable'], {'wrong letter to right': 1})


if __name__ == '__main__':
    unittest.main()
