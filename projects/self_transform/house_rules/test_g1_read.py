"""g1_read.py against a second way of working out each number, on a stand-in model with random weights. No checkpoint and no message of the test.
usage: python3 test_g1_read.py      needs torch, tokenizers and a C compiler
"""
import argparse
import contextlib
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
FROM = {name: folder for folder, names in {
    'helper_screen': ('common.py', 'inkling.py', 'passes.py', 'think.py', 'practice_hard.jsonl'), 'inkling_cpu_v1': ('cpu.py',), 'inkling_warp_v12/turns': ('incremental.py', 'read_cases.py'),
    'wgsl': ('long.py', 'generate.py'), 'lora_function': ('quick.py', 'shared.py', 'cost.py', 'parts.py'), 'lora_function/char': ('adapter.py', 'switch.py'), 'lora_function/ceam': ('ask.py',),
    'error_signals': ('record.py',), 'house_rules': ('g1_read.py',)}.items() for name in names}
WIDTH, LEVEL = 2304, '0.2'
SAID = '{"action":"refund","fee":"none","sign":"clerk"}'


def weights(torch, words):
    """One set of random weights that all 24 blocks share."""
    torch.manual_seed(0)
    near = lambda *shape: torch.randn(shape)/shape[-1]**.5
    one = lambda n: torch.rand(n) + .5
    w = {f'self_attn.{k}': v for k, v in {
        'q_proj.linear.weight': near(3072, WIDTH), 'q_proj.norm.scale': one(128), 'sink_proj.weight': near(24, WIDTH), 'o_proj.gate_proj.weight': near(3072, WIDTH), 'o_proj.linear.weight': near(WIDTH, 3072),
        'relative_position_bias.linear.weight': near(384, WIDTH), 'relative_position_bias.norm.scale': one(16), 'relative_position_bias.proj': torch.randn(16, 1024),
        **{f'{a}_proj.{k}': v for a in 'kv' for k, v in {'linear.weight': near(1024, WIDTH), 'sconv.weight_proj.weight': near(32, WIDTH), 'sconv.static_weight': torch.randn(4, 1024), 'sconv.conv1d.weight': torch.randn(1024, 1, 4)}.items()}}.items()}
    w |= {f'{a}_message_gate.{k}_proj.weight': v for a in ('q', 'k', 'v', 'mlp') for k, v in dict(down=near(16, 2*WIDTH), forget_gate=near(WIDTH, 16), message_gate=near(WIDTH, 16)).items()}
    w |= {f'{a}input_layernorm.weight': one(WIDTH) for a in ('', 'q_', 'k_', 'v_')} | {'post_attention_layernorm.weight': one(WIDTH), 'mlp_input.query': torch.randn(1, WIDTH)}
    w |= {f'{a}_convolution.conv1d.weight': torch.randn(WIDTH, 1, 4) for a in ('post_attention', 'post_mlp')} | {'gate': near(128, WIDTH)}
    top = {'model.embed_tokens.weight': torch.randn(words, WIDTH), 'model.embed_tokens.embed_norm.weight': one(WIDTH), 'model.message_input.qm_query': torch.randn(24*WIDTH),
           'model.message_input.kv_query': torch.randn(24*WIDTH), 'model.final_input.query': torch.randn(1, WIDTH), 'model.norm.weight': one(WIDTH), 'lm_head.weight': near(words, WIDTH)}
    return top, [w | {'attention_input.query': torch.randn(3 if i % 6 == 5 else 1, WIDTH)} for i in range(24)]


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler for a stand-in expert library')
class Read(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old, cls.tmp = os.getcwd(), tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name).resolve()
        os.chdir(cls.root)
        pins = dict(reversed(x.split()) for x in (HERE.parent/'error_signals/RUNNER.sha256').read_text().splitlines())
        for name, folder in FROM.items():
            shutil.copy(HERE.parent/folder/name, name)
            assert name not in pins or sha256(Path(name).read_bytes()).hexdigest() == pins[name], name
        Path('stub.c').write_text('void expert(void){}\n')
        subprocess.run(['cc', '-shared', '-o', 'expert.so', 'stub.c'], check=True)
        sys.path.insert(0, str(cls.root))
        import torch
        from tokenizers import AddedToken, Tokenizer, decoders, models, pre_tokenizers
        torch.set_num_threads(6)
        import cpu
        import g1_read
        letters = sorted(pre_tokenizers.ByteLevel.alphabet())
        tok = Tokenizer(models.BPE({c: n for n, c in enumerate(letters)}, []))
        tok.pre_tokenizer, tok.decoder = pre_tokenizers.ByteLevel(add_prefix_space=False), decoders.ByteLevel()
        tok.add_special_tokens([AddedToken(x, special=True) for x in ('<|content_thinking|>', '<|end_message|>', '<|message_model|>', '<|content_text|>', '<|message_system|>', '<|message_user|>', '<|content_model_end_sampling|>')])
        tok.add_tokens(['Yes', 'No'])
        (cls.root/'model').mkdir()
        tok.save('model/tokenizer.json')
        os.environ['MODEL'] = str(cls.root/'model')
        cls.torch, cls.g, cls.cpu = torch, g1_read, cpu
        g1_read.TOKENIZER = g1_read.sha('model/tokenizer.json')
        cpu.guard = lambda gib: None

        def moe(self, x, w, i):
            scores = cpu.t.sigmoid(x @ w['gate'].T)
            ids = cpu.t.argsort(scores, descending=True, stable=True)[:, :8]
            cls.leads.append(scores.sort(1, descending=True).values[:, 7:9])
            return x*scores.gather(1, ids).mean(1, keepdim=True)
        cpu.Model.moe = moe
        cls.leads = []
        cls.model = g1_read.passes.Folded.__new__(g1_read.passes.Folded)
        cls.model.d, cls.model.layers = weights(torch, tok.get_vocab_size())
        g1_read.load = lambda root, text: (cls.model, dict(runner='stand-in'))
        Path('requests.jsonl').write_text(''.join(json.dumps(dict(id=f'made-{n}', messages=[dict(role='user', content=f'Rules of the shop.\n\nMessage: a spade, {n} days')])) + '\n' for n in range(4)))
        shutil.copy('requests.jsonl', 'practice-requests.jsonl')

    @classmethod
    def tearDownClass(cls):
        os.chdir(cls.old)
        cls.tmp.cleanup()

    def arm(self, name, thoughts=('It was used. So the fee is none.', 'Short.', 'Hm.', 'This one was cut'), said=(SAID, '{"no":1}', SAID, SAID), **other):
        """One arm in quick.py's form. The last thought was cut."""
        g, out = self.g, self.root/name
        out.mkdir()
        text = g.Text(self.root/'model')
        asked = g.prompts(text, 'requests.jsonl', LEVEL)
        for n, (i, ids) in enumerate(asked.items()):
            row = dict(id=i, answer=said[n], ended=True, answer_tokens=len(text.code(said[n])), prompt_tokens=len(ids), prompt_sha=sha256(str(ids).encode()).hexdigest(),
                       think=dict(started=True, closed=n < 3, tokens=len(text.code(thoughts[n]))))
            for change in other.get('rows', {}).get(n, {}).items():
                row['think' if change[0] == 'tokens' else change[0]] = row['think'] | dict(tokens=change[1]) if change[0] == 'tokens' else change[1]
            g.log(out/'answers.jsonl', row)
            g.log(out/'private.jsonl', dict(id=i, text=thoughts[n]))
        g.write(out/'receipt.json', dict(model=self.cpu.PIN, tokenizer=g.TOKENIZER, adapter=None, examples=None, prefill=False, level=LEVEL, requests=g.sha('requests.jsonl'), answers=g.sha(out/'answers.jsonl'),
                                         modules=g.quick.engine()) | other.get('receipt', {}))
        return out

    def run_it(self, arm, count=False, same=0.):
        """The scores, and everything that was printed. Random weights choose other tokens, so `same` lets them through."""
        shown, out, before = io.StringIO(), self.root/f'{arm.name}-{count}-{same}.json', self.g.SAME
        self.g.SAME = same
        try:
            with contextlib.redirect_stdout(shown), self.torch.inference_mode():
                self.g.read(argparse.Namespace(output=out, requests=self.root/'requests.jsonl', arm=arm, count=count))
        finally:
            self.g.SAME = before
        return json.loads(out.read_text()) if out.exists() else None, shown.getvalue()

    def test_numbers_against_a_plain_reading(self):
        torch, g, d = self.torch, self.g, self.model.d
        arm = self.arm('plain')
        got, shown = self.run_it(arm)
        self.assertEqual([r['id'] for r in got['rows']], ['made-0', 'made-1', 'made-2'])  # the cut one is not read
        self.assertFalse('refund' in shown or 'spade' in shown or 'It was' in shown or 'made-' in shown, shown)
        text, thoughts = g.Text(self.root/'model'), [r['text'] for r in g.lines(arm/'private.jsonl')]
        asked = list(g.prompts(text, 'requests.jsonl', LEVEL).values())
        for n, (r, said) in enumerate(zip(got['rows'], g.lines(arm/'answers.jsonl'))):
            # the text as the runner fed it, spelled out, and read by long.py
            words = '<|content_thinking|>' + thoughts[n] + '<|end_message|><|message_model|><|content_text|>' + said['answer'] + '<|end_message|>'
            question = '<|content_model_end_sampling|><|message_user|><|content_text|>' + g.ASK + '<|end_message|><|message_model|><|content_text|>'
            ids = asked[n] + text.code(words + question)
            self.assertEqual(r['read'], len(ids))
            seen, block = [], self.model.block
            self.model.block = lambda i, *a: seen.append((i, block(i, *a))) or seen[-1][1]
            self.leads.clear()
            cache = g.long.Long(1, len(ids))
            cache.prefill(0, len(ids))
            with torch.inference_mode():
                h = self.model.read(ids, cache)
            del self.model.block
            say = lambda x: 30*torch.tanh(x @ d['lm_head.weight'].T/30)
            early = [x for i, x in seen if i == 17][1]
            early = early/(early**2).mean(-1, keepdim=True).add(1e-6).sqrt()*d['model.norm.weight']
            lead = torch.stack([x[:, 0] - x[:, 1] for x in self.leads])
            self.assertEqual(len(lead), 48)
            start = len(asked[n]) + 1
            thought = list(range(start, start + len(thoughts[n])))
            answer = list(range(start + len(thoughts[n]) + 3, start + len(thoughts[n]) + 3 + len(said['answer'])))
            self.assertEqual(''.join(text.tok.decode([ids[p]]) for p in answer), said['answer'])
            logp = {p: float(say(h[p - 1]).log_softmax(0)[ids[p]]) for p in thought + answer}
            before = {p: float(say(early[p - 1]).log_softmax(0)[ids[p]]) for p in thought + answer}

            def margin(p):
                s = say(h[p - 1])
                return float(s[ids[p]] - max(s[:ids[p]].max(), s[ids[p] + 1:].max()))
            values = answer if n == 1 else [answer[said['answer'].index(v, 8) + k] for v in ('refund', 'none', 'clerk') for k in range(len(v))]
            placed = text.row(asked[n], thoughts[n], said)
            self.assertEqual((placed['thought'], placed['answer'], placed['values'], placed['whole']), (thought, answer, values, ids))
            mean = lambda x: sum(x)/len(x)
            want = dict(R1=len(thoughts[n]), R2=-mean([logp[p] for p in thought]), R3=-sum(logp[p] for p in answer), R4=-min(map(margin, values)),
                        R5=float(say(h[-1])[text.code('No')[0]] - say(h[-1])[text.code('Yes')[0]]), I1=mean([logp[p] - before[p] for p in logp]), I2=-mean([float(lead[:, p - 1].min()) for p in logp]))
            for k, v in want.items():
                self.assertAlmostEqual(r[k], v, delta=2e-3, msg=f'{k} of answer {n}')
            self.assertEqual(r['same'], sum(int((d['lm_head.weight'] @ h[p - 1]).argmax()) == ids[p] for p in logp))

    def test_a_tie_is_not_chosen_again(self):
        """Greedy writing takes the first of two equal scores, and the higher of two that the cap makes equal."""
        torch, g = self.torch, self.g
        for raw, token, want in (([2., 2., 0.], 1, 0), ([2., 2., 0.], 0, 1), ([900., 800., 0.], 1, 0), ([900., 800., 0.], 0, 1), ([1., 2., 0.], 1, 1)):
            model = argparse.Namespace(head=torch.eye(3), d={'model.norm.weight': torch.ones(3)})
            state = torch.tensor([raw, raw])
            seen = g.written(model, dict(whole=[0, token], thought=[1], answer=[]), state, state, torch.ones(2))
            self.assertEqual(seen[1][2], want, (raw, token))

    def test_a_long_text_in_pieces(self):
        """Attention in rows, past the 1,024 places that most blocks see, against long.py's own."""
        torch, g = self.torch, self.g
        torch.manual_seed(1)
        n = 1500
        q, k, v, bias, proj, sink = torch.randn(n, 24, 128), torch.randn(n, 24, 128), torch.randn(n, 24, 128), torch.randn(n, 24, 16), torch.randn(16, 1024), torch.randn(n, 24)
        whole = g.Whole()
        whole.k = 4
        for full in (False, True):
            want = g.long.direct(q, k, v, bias, proj, sink, full)
            self.assertLess(float((whole.mix(q, k, v, bias, proj, sink) - want).abs().max()), 1e-4)

    def test_no_answer_is_left_out(self):
        arm = self.arm('odd', rows={1: dict(tokens=7)})
        with self.assertRaisesRegex(ValueError, '1 of 3 finished answers encode otherwise'):
            self.run_it(arm, count=True)
        empty = self.arm('empty', thoughts=('', 'Short.', '', ''))
        with self.assertRaisesRegex(ValueError, '2 of 3 finished thoughts are empty'):
            self.run_it(empty, count=True)
        cut = self.arm('oddcut', rows={3: dict(tokens=7)})  # an unfinished one is not read, so it can't stop the rest
        self.assertIn('3 finished', self.run_it(cut, count=True)[1])

    def test_refusals(self):
        with self.assertRaisesRegex(ValueError, 'longer than the plan allows'):
            before, self.g.RATE = self.g.RATE, 100
            try:
                self.run_it(self.arm('slow'), count=True)
            finally:
                self.g.RATE = before
        with self.assertRaisesRegex(ValueError, 'another engine'):
            self.run_it(self.arm('engine', receipt=dict(modules=self.g.quick.engine() | {'long.py': 'x'})), count=True)
        with self.assertRaisesRegex(ValueError, 'not an arm of stock'):
            self.run_it(self.arm('lora', receipt=dict(adapter='x')), count=True)
        with self.assertRaisesRegex(ValueError, 'other prompts'):
            self.run_it(self.arm('prompt', rows={2: dict(prompt_sha='x')}), count=True)
        with self.assertRaisesRegex(ValueError, 'void'):
            self.run_it(self.arm('void'), same=.98)
        self.assertFalse(json.loads((self.root/'void-False-0.98.json').read_text())['valid'])

    def test_made_up_answers_can_be_written(self):
        g, out, shown = self.g, self.root/'made', io.StringIO()
        with contextlib.redirect_stdout(shown), self.torch.inference_mode():
            g.answer(argparse.Namespace(output=out, requests=self.root/'requests.jsonl', level='low', window=190, answer=6))
        self.assertEqual((len(g.lines(out/'answers.jsonl')), json.loads((out/'receipt.json').read_text())['level']), (4, LEVEL))


if __name__ == '__main__':
    unittest.main()
