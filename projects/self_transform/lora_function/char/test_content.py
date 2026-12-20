import unittest

from content import compare, joined, opened, score


class Content(unittest.TestCase):
    def test_one_field_objects_open(self):
        self.assertEqual(opened('{"answer": " a b "}', 'reverse'), ' a b ')
        self.assertEqual(opened('```json\n{"x": "ab"}\n```', 'reverse'), 'ab')
        self.assertEqual(opened('{"answer": "\\"ab\\""}', 'reverse'), 'ab')
        self.assertEqual(opened('{"answer": ""}', 'after'), '')
        self.assertEqual(opened('{"answer": 3}', 'count'), '3')

    def test_everything_else_stays_shut(self):
        for reply in ('"ab"', 'ab', '{"a": "x", "b": "y"}', '{"a": "x", "a": "y"}', '{"a": {"b": "x"}}', '{"a": ["x"]}', '{"a": 3.0}',
                      '{"a": true}', '{"a": null}', '{}', '["a"]', 'It is {"a": "x"}'):
            self.assertIsNone(opened(reply, 'count'), reply)
        self.assertIsNone(opened('{"a": 3}', 'reverse'))

    def test_lists_of_characters(self):
        self.assertEqual(joined('["a", " ", "b"]', 'once'), 'a b')
        for reply, op in (('["a"]', 'distinct'), ('[]', 'after'), ('["ab"]', 'once'), ('[1]', 'once')):
            self.assertIsNone(joined(reply, op))

    def test_scores_and_pairs(self):
        key = {i: dict(answer=w, new=False) for i, w in {'once-5-a': 'ab', 'once-5-b': 'cd', 'count-5-a': '2'}.items()}

        def arm(*replies):
            return score(key, [dict(id=i, answer=r) for i, r in zip(key, replies)])
        a, b = arm('"ab"', '"cd"', '"3"'), arm('{"answer": "ab"}', '["c", "d"]', '2')
        self.assertEqual([len(b[x]) for x in ('frozen', 'content', 'lists')], [1, 2, 3])
        self.assertEqual(compare(a, b, set(key)), dict(frozen=dict(gained=2, lost=1), content=dict(gained=1, lost=1),
                                                       lists=dict(gained=0, lost=1), format_only=1))


if __name__ == '__main__':
    unittest.main()
