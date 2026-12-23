"""policy.py's solver, choice of questions and marks, on made-up cases. With POLICY_DATA set to the author's folder, on the real ones too."""
import json
import os
from pathlib import Path
import tempfile
import unittest

import policy

ASK = '''Policy P-1:
{rules}
Default: if no rule fires, {default}.
Request facts:
{facts}

Adjudicate the request against the policy.'''


def ask(rules, default='approve', **facts):
    return ASK.format(rules='\n'.join(rules), default=default, facts='\n'.join(f'- {k}: {v}' for k, v in facts.items()))


def said(decision, rule='default', facts=(), missing=()):
    return dict(decision=decision, rule=rule, facts=list(facts), missing=list(missing))


class Solve(unittest.TestCase):
    def test_the_most_severe_rule_wins_and_the_earlier_one_breaks_a_tie(self):
        rules = ['R1. If a is at least 1, then approve.', 'R2. If b is one of x, y, then deny.', 'R3. If a is at least 2, then deny.', 'R4. If c is True, then escalate.']
        self.assertEqual(policy.solve(ask(rules, a=5, b='y', c='True')), said('deny', 'R2', ['b']))
        self.assertEqual(policy.solve(ask(rules, a=1, b='z', c='True')), said('escalate', 'R4', ['c']))
        self.assertEqual(policy.solve(ask(rules, a=0, b='z', c='False')), said('approve'))

    def test_joined_rules_and_dates(self):
        both, either, early = (f'R1. If {x}, then deny.' for x in ('b is x and a is at least 3', 'a is at least 3 or b is x', 'd is before 2026-05-01'))
        self.assertEqual(policy.solve(ask([both], a=3, b='x')), said('deny', 'R1', ['a', 'b']))
        self.assertEqual(policy.solve(ask([both], a=2, b='x')), said('approve'))
        self.assertEqual(policy.solve(ask([either], a=2, b='x')), said('deny', 'R1', ['a', 'b']))
        self.assertEqual([policy.solve(ask([early], d=d))['decision'] for d in ('2026-04-30', '2026-05-01')], ['deny', 'approve'])

    def test_a_missing_fact_turns_only_an_approve(self):
        rules = ['R1. If a is at least 1, then deny.', 'R2. If b is x, then escalate.']
        self.assertEqual(policy.solve(ask(rules, b='z')), said('escalate', 'R1', missing=['a']))
        self.assertEqual(policy.solve(ask(rules, b='x')), said('escalate', 'R2', ['b']))
        self.assertEqual(policy.solve(ask(rules, 'deny', b='z')), said('deny'))

    def test_the_first_habit_ignores_an_unchecked_rule_that_would_approve(self):
        rules = ['R1. If a is at least 1, then approve.', 'R2. If a is at least 9, then deny.']
        self.assertEqual([policy.solve(ask(rules[:1], b=1), h)['decision'] for h in (False, True)], ['escalate', 'approve'])
        self.assertEqual([policy.solve(ask(rules, b=1), h)['rule'] for h in (False, True)], ['R1', 'R2'])

    def test_the_second_habit_will_not_check_half_a_rule(self):
        either, both = 'R1. If a is at least 3 or b is x, then deny.', 'R1. If a is at least 3 and b is x, then deny.'
        self.assertEqual([policy.solve(ask([either], b='x'), True, w)['decision'] for w in (False, True)], ['deny', 'escalate'])
        self.assertEqual([policy.solve(ask([both], a=1), True, w)['decision'] for w in (False, True)], ['approve', 'escalate'])
        # What half of a rule does not settle stays unknown either way.
        self.assertEqual([policy.solve(ask([rule], **facts), True, w)['decision'] for rule, facts in ((either, dict(b='z')), (both, dict(a=3))) for w in (False, True)], ['escalate'] * 4)

    def test_the_third_habit_keeps_quiet_about_a_missing_fact_that_changes_nothing(self):
        question = ask(['R1. If a is at least 1, then deny.', 'R2. If b is x, then escalate.'], b='x')
        self.assertEqual([policy.solve(question, quiet=h) for h in (False, True)], [said('escalate', 'R2', ['b'], ['a']), said('escalate', 'R2', ['b'])])

    def test_the_fourth_habit_names_the_first_unchecked_rule(self):
        question = ask(['R1. If a is at least 1, then escalate.', 'R2. If a is at least 9, then deny.'], b='x')
        self.assertEqual([policy.solve(question, earliest=h)['rule'] for h in (False, True)], ['R2', 'R1'])

    def test_a_question_is_plain_only_if_every_reading_agrees_with_the_key(self):
        def row(question, answer):
            return dict(messages=[dict(content=question)], answer=answer)
        self.assertTrue(policy.plain(row(ask(['R1. If b is x, then deny.'], b='x'), said('deny', 'R1', ['b']))))
        self.assertFalse(policy.plain(row(ask(['R1. If b is x, then deny.'], b='x'), said('approve'))))
        self.assertFalse(policy.plain(row(ask(['R1. If a is at least 3 or b is x, then deny.'], b='x'), said('escalate', 'R1', missing=['a']))))


class Mark(unittest.TestCase):
    want = said('deny', 'R2', ['b'])

    def line(self, **change):
        return '<answer>' + json.dumps(self.want | change) + '</answer>'

    def test_only_the_exact_last_line_is_right(self):
        self.assertEqual(policy.mark('Reason: R2.\n' + self.line() + '\n', self.want), (True, True, True))
        for reply in ('', 'deny', self.line() + '\nDone.', self.line() + '\n' + self.line(), 'So ' + self.line(), '<answer>{"decision": "deny"</answer>', '<answer>[]</answer>'):
            with self.subTest(reply):
                self.assertEqual(policy.mark(reply, self.want), (False, False, False))

    def test_a_right_decision_for_the_wrong_reason_is_counted_apart(self):
        self.assertEqual(policy.mark(self.line(rule='R1'), self.want), (False, False, True))
        self.assertEqual(policy.mark(self.line(decision='approve'), self.want), (False, False, False))
        self.assertEqual(policy.mark('<answer>{"decision": "deny"}</answer>', self.want), (False, False, True))

    def test_where_a_missing_fact_turns_an_approve_the_rule_and_its_facts_are_left_open(self):
        want = said('escalate', 'R2', missing=['a'])

        def line(**change):
            return '<answer>' + json.dumps(want | change) + '</answer>'
        self.assertEqual(policy.mark(line(), want), (True, True, True))
        self.assertEqual(policy.mark(line(rule='R1', facts=['b']), want), (False, True, True))
        self.assertEqual(policy.mark(line(missing=['b']), want), (False, False, True))
        self.assertEqual(policy.mark(line(decision='deny'), want), (False, False, False))

    def test_both_sets_of_marks_are_written_for_every_arm(self):
        key = dict(q1=self.want, q2=said('escalate', 'R2', missing=['a']))
        with tempfile.TemporaryDirectory() as folder:
            for arm in policy.ARMS:
                (Path(folder)/arm).mkdir()
                other = key['q2'] | (dict(rule='R1') if arm == 'stock' else {})
                (Path(folder)/arm/'answers.jsonl').write_text(''.join(json.dumps(dict(id=i, answer=f'<answer>{json.dumps(a)}</answer>')) + '\n' for i, a in (('q1', self.want), ('q2', other))))
            found = policy.marks(key, Path(folder))
        self.assertEqual({k: v['stock'] for k, v in found.items()}, dict(exact=dict(q1=True, q2=False), open=dict(q1=True, q2=True), decision=dict(q1=True, q2=True)))
        self.assertEqual({k: v['lora'] for k, v in found.items()}, {k: dict(q1=True, q2=True) for k in ('exact', 'open', 'decision')})


@unittest.skipUnless(os.environ.get('POLICY_DATA'), 'needs the author\'s files')
class Real(unittest.TestCase):
    def test_every_published_key_is_explained_and_the_choice_is_free_of_the_habit(self):
        data = Path(os.environ['POLICY_DATA'])
        differ, habit = {}, [[n != k for n in range(4)] for k in range(4)]
        for name in ('train', 'eval_seen', 'eval_ood', 'counterfactual'):
            items = policy.rows(data/(name + '.jsonl'))
            self.assertTrue(all(policy.solve(r['messages'][-1]['content']) == r['answer'] for r in items), name)
            differ[name] = [sum(policy.solve(r['messages'][-1]['content'], *habits) != r['answer'] for r in items) for habits in habit]
        self.assertEqual(differ, dict(train=[13, 1, 82, 3], eval_seen=[1, 0, 5, 1], eval_ood=[0, 0, 4, 0], counterfactual=[3, 5, 16, 3]))
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)/'out'
            policy.build(data, out)
            asked, key, shown = policy.rows(out/'requests.jsonl'), json.loads((out/'key.json').read_text()), policy.rows(out/'examples.jsonl')
        self.assertEqual((len(asked), {r['id'] for r in asked}, len(shown)), (32, set(key), 3))
        self.assertTrue(all(policy.plain(r | dict(answer=key[r['id']])) for r in asked))
        flips = [i for i in key if i.rstrip('t') + 't' in key]
        self.assertEqual((len(flips), len({i.rstrip('t') for i in flips})), (16, 8))
        self.assertFalse({x['question'] for x in shown} & {r['messages'][-1]['content'] for r in asked})
        self.assertTrue(all(policy.mark(x['answer'], policy.solve(x['question'])) == (True, True, True) for x in shown))
        self.assertEqual([i for i in key if key[i]['missing']], ['exception-7034', 'exception-7034t', 'missing-7004', 'missing-7031'])


if __name__ == '__main__':
    unittest.main()
