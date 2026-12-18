"""Check that the second-language verifier catches altered coefficients and choices."""
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from common import compact, instruction, order, write
from test_policy import observation, reply
from test_score import finalize
from policy import choose, train


def generate(base):
    ids = order()
    for phase, seq in [('teach', ids['lens']+ids['learn']), ('test', ids['test'])]:
        for f in ('local', 'peer'):
            (base/phase/f).mkdir(parents=True)
        items = [dict(id=k, question='Question?', item=f'item {i}.') for i, k in enumerate(seq)]
        rows = [dict(observation(i), id=k) for i, k in enumerate(seq)]
        helpers = [reply(r, bool(i % 3)) for i, r in enumerate(rows)]
        for r, q, helper in zip(rows, items, helpers, strict=True):
            first = ('<|message_system|><|content_text|>Thinking effort level: 0<|end_message|>'
                     '<|message_user|><|content_text|>' + instruction(q) +
                     '<|end_message|><|message_model|><|content_text|>Answer:')
            second = ('<|im_start|>user\n' + instruction(q) +
                      '<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\nAnswer:')
            r.update(prompt_sha=sha256(first.encode()).hexdigest())
            helper.update(bytes=len(second), prompt_sha=sha256(second.encode()).hexdigest())
        for path, panel in [(base/(phase+'.jsonl'), items), (base/phase/'local/local.jsonl', rows),
                            (base/phase/'peer/calls.jsonl', helpers)]:
            path.write_text(''.join(map(compact, panel)))
        if phase == 'teach':
            key = {item: ('Yes' if i % 5 == 0 else 'No') for i, item in enumerate(seq)}
            write(base/'teach.json', key)
            model = train(rows, helpers, key, 96)
            write(base/'model.json', model)
    plans = choose(rows, model)
    write(base/'choices.json', plans)
    write(base/'decisions.json', finalize(plans, model, helpers))
    return model, plans


class Reconstruction(unittest.TestCase):
    def test_changes(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            model, plans = generate(root)
            cmd = ['node', str(Path(__file__).parent/'crosscheck.mjs'), folder]
            result = subprocess.run(cmd, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            plans[0]['selected']['FC'] ^= 1
            (root/'choices.json').write_text(compact(plans))
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            model['ask']['C'][1] += .00001
            (root/'model.json').write_text(compact(model))
            self.assertNotEqual(subprocess.run(cmd+['teach'], capture_output=True).returncode, 0)
