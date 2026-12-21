"""bins.py writes the prompt the #3 author's chat template renders. The worker's own modules are stood in for."""
from pathlib import Path
import sys
import types
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent/'char'))
import adapter  # noqa: E402,F401

NAMES = dict(ask=(), cpu=(), generate=(), passes=(), common=('check', 'clock', 'log', 'sha', 'write'), inkling=('TOKENIZER',))
real = {n: sys.modules.get(n) for n in NAMES}
sys.modules.update({n: types.SimpleNamespace(**dict.fromkeys(x)) for n, x in NAMES.items()})
sys.modules['think'] = types.SimpleNamespace(THINK='<|content_thinking|>', END='<|end_message|>', MODEL='<|message_model|>',
                                             TEXT='<|content_text|>')
sys.modules['common'].check = lambda ok, why: None if ok else (_ for _ in ()).throw(RuntimeError(why))
import bins  # noqa: E402

for n, module in real.items():
    sys.modules.pop(n) if module is None else sys.modules.update({n: module})
sys.modules.pop('think')

ROW = dict(id='fresh-x', messages=[dict(role='system', content='You are a helpful assistant.'), dict(role='user', content='Q?')])
# What the author's chat_template.jinja renders for ROW at reasoning_effort "minimal", with the model's turn opened after it.
TEMPLATE = ('<|message_system|><|content_text|>You are a helpful assistant.<|end_message|>'
            '<|message_system|><|content_text|>Thinking effort level: 0.1<|end_message|>'
            '<|message_user|><|content_text|>Q?<|end_message|><|message_model|>')


class Prompt(unittest.TestCase):
    def test_minimal_effort_matches_the_template(self):
        self.assertEqual(bins.text(ROW, 'stock-0.1'), TEMPLATE)
        self.assertEqual(bins.text(ROW, 'state-0.1'), TEMPLATE)

    def test_other_arms_change_only_their_level_or_sentence(self):
        self.assertEqual(bins.text(ROW, 'stock-0'), TEMPLATE.replace('level: 0.1', 'level: 0'))
        self.assertEqual(bins.text(ROW, 'stock-0.05'), TEMPLATE.replace('level: 0.1', 'level: 0.05'))
        self.assertEqual(bins.text(ROW, 'stock-brief'), TEMPLATE.replace('Q?', 'Q?\nThink in under 30 words.'))

    def test_only_state_carries_the_adapter(self):
        self.assertEqual({a for a, v in bins.ARMS.items() if v[2]}, {'state-0.1'})

    def test_roles_are_checked(self):
        with self.assertRaises(RuntimeError):
            bins.text(dict(ROW, messages=ROW['messages'][::-1]), 'stock-0.1')


if __name__ == '__main__':
    unittest.main()
