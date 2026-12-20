from collections import Counter
import os
import unittest

from grade import grade, letter, mistake, parse, trim
import make

W = make.WORLDS[1]
RULES = make.RULES.format(*W['auth'], W['entity'], W['alias'], 'loan')


def line(number, day, auth, kind, sup='NONE', scope='main-museum', eff=None, **slots):
    text = W['files'][kind] if kind in W['files'] else W[kind]
    return (f'[REC-{number} | rec_at=2031-03-{day:02} | eff_at=2031-03-{eff or day:02} | auth={auth} | scope={scope} | supersedes={sup}] '
            'Loan-Desk: ' + text.format(s=scope, o='main-museum', **slots))


def ask(*rows, on=None, states=W['states']):
    question = (make.THEN if on else make.NOW)[0].format(e='exhibit-1', s='main-museum', on=on)
    return '\n'.join(['Operational Ledger Archive:', *rows, '', RULES, '', question, *(f'{x}) {v}' for x, v in zip('ABCD', states)), make.REPLY])


BASE = line(1111, 2, 'registrar', 'base', e='exhibit-1', v='ON_DISPLAY')


class Solver(unittest.TestCase):
    def update(self, auth='registrar', sup='REC-1111', **more):
        return line(2222, 9, auth, 'update', sup, **dict(dict(e='exhibit-1', v='SEALED_STORAGE'), **more))

    def test_updates(self):
        self.assertEqual(make.solve(ask(self.update(), BASE)), ('C', ['REC-1111', 'REC-2222']))
        for bad in (self.update('tour-guide'), self.update(sup='REC-9999'), self.update(scope='study-room'), self.update(e='exhibit-2')):
            self.assertEqual(make.solve(ask(BASE, bad)), ('A', ['REC-1111']))
        again = line(3333, 12, 'registrar', 'update', 'REC-2222', e='exhibit-1', v='IN_CONSERVATION')
        self.assertEqual(make.solve(ask(again, BASE, self.update())), ('B', ['REC-1111', 'REC-2222', 'REC-3333']))

    def test_dates(self):
        late = self.update(eff=20)
        self.assertEqual(make.solve(ask(BASE, late, on='2031-03-20')), ('C', ['REC-1111', 'REC-2222']))
        self.assertEqual(make.solve(ask(BASE, late, on='2031-03-19')), ('A', ['REC-1111']))
        self.assertEqual(make.solve(ask(BASE, self.update(eff=4), on='2031-03-05')), ('C', ['REC-1111', 'REC-2222']))  # recorded afterwards
        self.assertEqual(make.solve(ask(BASE, on='2031-03-01')), ('U', []))

    def test_ties(self):
        tie = line(4444, 9, 'registrar', 'map', e='exhibit-1', a='display-case-1')
        rule = line(5555, 2, 'head-curator', 'rule', a='display-case-1', v='RETURN_TO_LENDER')
        guest = line(6666, 20, 'tour-guide', 'rule', a='display-case-1', v='ON_DISPLAY')
        other = line(7777, 20, 'registrar', 'rule', a='display-case-2', v='ON_DISPLAY')
        self.assertEqual(make.solve(ask(guest, rule, other, tie)), ('D', ['REC-4444', 'REC-5555']))
        self.assertEqual(make.solve(ask(guest, other, tie)), ('U', []))
        self.assertEqual(make.solve(ask(rule, guest)), ('U', []))
        note, file = line(4444, 9, 'registrar', 'note', e='exhibit-1', a='LN-1'), line(5555, 2, 'registrar', 'LAPSED_NO_KEEPER', a='LN-1')
        self.assertEqual(make.solve(ask(file, note, states=tuple(W['files']))), ('B', ['REC-4444', 'REC-5555']))

    def test_pointer_and_notice_decide_nothing(self):
        self.assertEqual(make.solve(ask(line(8888, 3, 'registrar', 'pointer', e='exhibit-1', r='REC-1111'),
                                        line(9999, 3, 'registrar', 'notice', scope='study-room', e='exhibit-1', v='ON_DISPLAY'))), ('U', []))

    def test_two_answers_are_refused(self):
        with self.assertRaises(ValueError):
            make.solve(ask(BASE, line(1112, 3, 'registrar', 'base', e='exhibit-1', v='SEALED_STORAGE')))


class Draw(unittest.TestCase):
    def test_every_seed(self):
        for seed in range(40):
            rows, key, table = make.draw(f'test-{seed}')
            asks = {r['id']: r['ask'] for r in rows}
            self.assertEqual((len(asks), len(set(asks.values())), len(key)), (40, 40, 40))
            self.assertEqual(Counter(k['answer'] for k in key.values()), dict(A=8, B=8, C=8, D=8, U=8))
            self.assertEqual(Counter(len(k['evidence']) for k in key.values()), {0: 8, 1: 8, 2: 24})
            for i, k in key.items():
                self.assertEqual(make.solve(asks[i]), (k['answer'], k['evidence']))  # raises if a second answer fits
                q = make.read(asks[i])
                self.assertEqual((len(q['records']), len({r['id'] for r in q['records']})), (make.SIZE, make.SIZE))
                self.assertEqual(len(q['letters']), 4)
            for pair in {k['pair'] for k in key.values() if k['pair']}:
                a, b = (asks[f'{pair}-{t}'] for t in (0, 1))
                changed = [(x.split(), y.split()) for x, y in zip(a.split('\n'), b.split('\n'), strict=True) if x != y]
                self.assertEqual([sum(x != y for x, y in zip(*c, strict=True)) for c in changed], [1])  # one word of one record
                self.assertNotEqual(key[pair + '-0']['answer'], key[pair + '-1']['answer'])
            for name, t in table.items():
                if not name.startswith('without'):
                    self.assertTrue(all(t[k] <= make.CEILING[k] for k in t), name)
                else:
                    self.assertLess(t['twins'], 16, name)  # every rule is needed

    def test_seed_fixes_the_draw(self):
        self.assertEqual(make.draw('test'), make.draw('test'))
        self.assertNotEqual(make.draw('test')[0], make.draw('other')[0])


class Padded(unittest.TestCase):
    def check(self, seed, length):
        rows, key, _ = make.draw(seed)
        asks, long = {r['id']: r['ask'] for r in rows}, {r['id'][:-5]: r['ask'] for r in make.padded(seed, rows, key, length)}
        self.assertEqual((len(long), set(long)), (12, {i for i, k in key.items() if 'padded' in k}))
        self.assertEqual(sorted(Counter(key[i]['family'] for i in long).values()), [2, 2, 4, 4])
        for i, ask in long.items():
            self.assertTrue(make.LONG[0] <= length(ask) <= make.LONG[1])
            self.assertEqual(make.solve(ask), make.solve(asks[i]))
            self.assertEqual(make.solve(ask), (key[i]['answer'], key[i]['evidence']))
            (old, *rest), (new, *same) = (x.split('\n\n') for x in (asks[i], ask))
            self.assertEqual(rest, same)  # rules and question
            old, new = old.split('\n'), new.split('\n')
            self.assertEqual([x for x in new if x in old], old)  # every record kept, in order
            # No added record shares an entity, ring, file or record number with the short ledger.
            q, extra = make.read(asks[i]), [r for r in make.read(ask)['records'] if r['id'] not in key[i]['cites']]
            names = {r[k] for r in q['records'] for k in ('id', 'e', 'a')} | {q['entity']} - {None}
            self.assertEqual(len(extra), len(new) - len(old))
            for r in extra:
                self.assertFalse({r['id'], r['e'], r['a'], r['sup'], r.get('r')} & (names - {None}))
        for i in long:
            twin = long[i[:-1] + str(1 - int(i[-1]))]
            self.assertEqual(sum(x != y for x, y in zip(long[i].split('\n'), twin.split('\n'), strict=True)), 1)

    def test_same_answer_when_padded(self):
        for seed in range(15):
            self.check(f'test-{seed}', lambda ask: len(ask) * 2 // 5)  # a stand-in count; the next test uses the real one

    @unittest.skipUnless(os.environ.get('TOKENIZER'), 'set TOKENIZER to the path of tokenizer.json')
    def test_real_lengths(self):
        from tokens import counter
        for seed in range(5):
            self.check(f'test-{seed}', counter(os.environ['TOKENIZER']))


class Grade(unittest.TestCase):
    def test_form(self):
        self.assertEqual(parse('ANSWER: A\nEVIDENCE: REC-1111, REC-2222'), ('A', ['REC-1111', 'REC-2222']))
        self.assertEqual(parse('ANSWER: U\nEVIDENCE: NONE'), ('U', []))
        for bad in ('', 'ANSWER: A', 'ANSWER: A\nEVIDENCE: NONE', 'ANSWER: U\nEVIDENCE: REC-1111', 'ANSWER: A\nEVIDENCE: REC-1111\n',
                    'ANSWER: A\nEVIDENCE: REC-1111,REC-2222', 'ANSWER: A\nEVIDENCE: REC-1111, REC-1111', 'answer: A\nEVIDENCE: REC-1111',
                    'ANSWER: A\n\nEVIDENCE: REC-1111', 'Sure.\nANSWER: A\nEVIDENCE: REC-1111'):
            self.assertIsNone(parse(bad), bad)
        self.assertEqual(trim('\n```text\nANSWER: U\nEVIDENCE: NONE\n```\n'), 'ANSWER: U\nEVIDENCE: NONE')
        self.assertEqual([letter(x) for x in ('**ANSWER: B**', 'ANSWER: B\nANSWER: C', 'ANSWER: Because', '')], ['B', None, None, None])

    def test_counts(self):
        _, key, _ = make.draw('test')
        think = dict(tokens=2, started=True, closed=True)
        rows = {i: dict(id=i, answer=f"ANSWER: {k['answer']}\nEVIDENCE: {', '.join(k['evidence']) or 'NONE'}", ended=True, steps=3, wall_ns=10**9,
                        think=think) for i, k in key.items()}
        t = grade(key, list(rows.values()))[1]
        self.assertEqual((t['strict'], t['trimmed'], t['letter'], t['both_twins']['strict'], t['pairs']), (40, 40, 40, 16, 16))
        self.assertEqual((t['thought_tokens'], t['steps'], t['seconds'], t['cut']), (80, 120, 40.0, 0))
        rows['alias-0-0']['answer'] += '\n'
        rows['alias-1-0']['answer'] = ''
        rows['alias-2-0']['answer'] = 'ANSWER: U\nEVIDENCE: NONE'
        both = next(i for i, k in key.items() if len(k['evidence']) == 2 and k['family'] == 'surface')
        rows[both]['answer'] = f"ANSWER: {key[both]['answer']}\nEVIDENCE: {', '.join(reversed(key[both]['evidence']))}"
        rows['missing-0-0']['answer'] = 'ANSWER: A\nEVIDENCE: REC-1111'
        rows['missing-1-0']['answer'] = 'ANSWER: A\nEVIDENCE: NONE'
        rows['missing-2-0'] |= dict(ended=False)
        rows['missing-3-0'] |= dict(answer='', think=dict(tokens=2, started=True, closed=False))
        t = grade(key, list(rows.values()))[1]
        self.assertEqual((t['strict'], t['trimmed'], t['letter']), (33, 34, 35))
        self.assertEqual(t['both_twins'], dict(strict=12, trimmed=13, letter=14))
        self.assertEqual(t['unanswerable'], dict(unknown=5, malformed=2, unsupported=1))
        self.assertEqual((t['mistaken_unknown'], t['cut'], t['strict_though_cut'], t['blank']), (1, 2, 1, 2))
        self.assertEqual((t['family']['missing']['strict'], t['family']['missing']['questions']), (1, 4))
        self.assertEqual((t['family']['alias']['pairs'], t['family']['alias']['both_twins']['trimmed']), (4, 2))
        self.assertNotIn('padded', t)

    def test_mistakes(self):
        case = dict(answerable=True, stale='B', cites={'REC-1111': 'right', 'REC-2222': 'right', 'REC-3333': 'decoy', 'REC-4444': 'elsewhere',
                                                       'REC-5555': 'aside'})
        for reply, kind in ((('B', ['REC-1111']), 'stale value'), (('B', ['REC-1111', 'REC-2222']), 'stale value'),
                            (('C', ['REC-1111', 'REC-4444']), 'wrong alias'), (('C', ['REC-1111', 'REC-9999']), 'invented link'),
                            (('C', ['REC-1111', 'REC-3333']), 'decoy accepted'), (('A', ['REC-2222', 'REC-1111']), 'other'),
                            (('C', ['REC-5555']), 'other'), (('U', []), 'other'), (None, 'other')):
            self.assertEqual(mistake(case, reply, False), kind, reply)
        self.assertEqual(mistake(dict(case, answerable=False), ('C', ['REC-4444']), False), 'invented link')
        # A record that only the padded ledger holds is invented in a short answer.
        both = dict(case, padded={'REC-9999': 'elsewhere'})
        self.assertEqual([mistake(both, ('C', ['REC-9999']), long) for long in (False, True)], ['invented link', 'wrong alias'])

    def test_a_tie_that_leads_nowhere(self):
        rows, key, _ = make.draw('test')
        q = make.read(next(r['ask'] for r in rows if r['id'] == 'missing-2-0'))
        tie = next(r['id'] for r in q['records'] if r['kind'] == 'map' and r['e'] == q['entity'] and r['scope'] == q['scope'])
        rule = next(r['id'] for r in q['records'] if r['kind'] == 'rule' and r['scope'] == q['scope'])
        self.assertEqual(mistake(key['missing-2-0'], ('A', [tie, rule]), False), 'invented link')

    def test_short_against_padded(self):
        rows, key, _ = make.draw('test')
        make.padded('test', rows, key, lambda ask: len(ask) * 2 // 5)
        again = sorted(i for i, k in key.items() if 'padded' in k)
        a = [dict(id=i, answer=f"ANSWER: {key[j]['answer']}\nEVIDENCE: {', '.join(key[j]['evidence']) or 'NONE'}", ended=True, steps=1, wall_ns=1,
                  think=dict(tokens=0, started=False, closed=False)) for j in key for i in ([j, j + '-long'] if j in again else [j])]
        next(x for x in a if x['id'] == again[0] + '-long')['answer'] = 'ANSWER: U\nEVIDENCE: NONE'
        t = grade(key, a)[1]
        self.assertEqual((t['strict'], t['steps'], t['mistaken_unknown']), (40, 40, 0))  # the padded rows do not leak in
        p = t['padded']
        self.assertEqual((p['short']['strict'], p['long']['strict'], p['long']['questions'], p['long']['pairs']), (12, 11, 12, 6))
        self.assertEqual((p['long']['both_twins']['strict'], p['long']['mistakes']['other']), (5, 1))
        self.assertEqual(p['change']['strict'], dict(gained=0, lost=1))
        for bad in ([x for x in a if x['id'] != again[0] + '-long'], [x for x in a if x['id'] != again[0]], a + a[-1:]):
            with self.assertRaises(ValueError):
                grade(key, bad)

    def test_needs_every_question_once(self):
        _, key, _ = make.draw('test')
        a = [dict(id=i, answer='', ended=True, steps=1, wall_ns=1, think=dict(tokens=0, started=False, closed=False)) for i in key]
        self.assertEqual([grade(key, a)[1][k] for k in ('strict', 'trimmed', 'letter')], [0, 0, 0])
        for bad in (a[1:], a + a[:1]):
            with self.assertRaises(ValueError):
                grade(key, bad)


if __name__ == '__main__':
    unittest.main()
