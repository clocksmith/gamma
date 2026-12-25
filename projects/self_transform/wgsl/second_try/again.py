"""PLAN.md's second attempts at the shaders that failed the one small test. usage: again.py OUT QUESTIONS.jsonl TRIES.jsonl ARM... [--count]

QUESTIONS are ../programs/draw.mjs's. TRIES are check.mjs's: the failed answer to a question and the message about it. Only questions with a failed try are asked again.
Arms that start with `told` get the answer and the message back and decode greedily. Arms that start with `fresh` see the first prompt again and draw each token.
Runs on the processor, from the folder that holds the whole-shader test's engine. No answer key enters this process. MODEL is the checkpoint folder.
"""
import argparse
from hashlib import sha256
import inspect
import json
from pathlib import Path

import torch

import generate
import quick
import whole
import worker
from common import check

WINDOW, ANSWER, THINK, LANES, HEAT, SEED = 8192, 1000, 3000, 8, .7, 'second-try-1'
MEND = '\n\nMend it. Return the whole shader, with the declarations, in one ```wgsl code block and nothing else.'
tries, drawn = {}, {}


def prompt(tok, row, arm):
    ask = lambda x: whole.ASK.format(spec=x['spec'], code=x['code'])
    before = [dict(question=ask(x), thought=None, answer=f"```wgsl\n{x['answer']}\n```") for x in row['shown'][-whole.SHOW:]]
    first = whole.NOTES + '\n\n' + ask(row)
    if arm.startswith('told'):
        failed = {k: tries[row['id']][k].replace('<|', '< |') for k in ('answer', 'message')}  # so that no answer can open a turn of its own
        before.append(dict(question=first, thought=None, answer=failed['answer']))
        first = failed['message'] + MEND
    return quick.prompt(tok, dict(id=row['id'], messages=[dict(role='user', content=first)]), worker.LEVEL, WINDOW, ANSWER + THINK, before)


def pick(model, h, ids, arm):
    """The next token of each lane. A drawn one depends on the seed, the arm, the question and the lane's own probabilities, so not on the other lanes."""
    best = model.top(h)
    if not arm.startswith('fresh'):
        return best
    chance = (30*torch.tanh(h @ model.head.T/30)/HEAT).softmax(1).double()
    out = []
    for row, i in zip(chance, ids):
        if (arm, i) not in drawn:
            drawn[arm, i] = torch.Generator().manual_seed(int.from_bytes(sha256(f'{SEED} {arm} {i}'.encode()).digest()[:7], 'big'))
        at = torch.rand(1, generator=drawn[arm, i], dtype=torch.float64)*row.sum()
        out.append(min(int(torch.searchsorted(row.cumsum(0), at)), len(row) - 1))
    return out


def patched():
    """generate.serve with this file's pick and the arms' limit on the thought."""
    source = inspect.getsource(generate.serve)
    for old, new in (("lane['room'] = WINDOW - len(ids) - ANSWER - 6", "lane['room'] = min(MOST, WINDOW - len(ids) - ANSWER - 6)"),
                     ('first = model.top(model.read(ids, cache)[-1:])[0]', 'first = PICK(model, model.read(ids, cache)[-1:], [rid], out.name)[0]'),
                     ('tops = model.top(h)', "tops = PICK(model, h, [lanes[j]['id'] for j in live], out.name)")):
        check(source.count(old) == 1, 'the answer loop')
        source = source.replace(old, new)
    generate.PICK = pick
    exec(compile(source, 'serve', 'exec'), vars(generate))


def settings(arms, path):
    tries.update((r['id'], r) for r in map(json.loads, Path(path).read_text().splitlines()) if not r['passes'])
    check(arms and all(a in ('fresh1', 'fresh2', 'told1', 'told2') for a in arms) and len(set(arms)) == len(arms) and tries, 'arms and tries')
    worker.WINDOW, worker.ANSWER, generate.LANES, worker.prompt, worker.capped = WINDOW, ANSWER, LANES, prompt, patched
    worker.ARMS = {a: (True, False, THINK) for a in arms}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('questions', type=Path)
    p.add_argument('tries', type=Path)
    p.add_argument('arms', nargs='+')
    p.add_argument('--count', action='store_true', help='print the prompt sizes and stop before the model loads')
    a = p.parse_args()
    settings(a.arms, a.tries)
    asked = a.output.with_suffix('.asked.jsonl')  # the questions with a failed try, in the first test's order
    text = ''.join(x + '\n' for x in a.questions.read_text().splitlines() if json.loads(x)['id'] in tries)
    check(len(text.splitlines()) == len(tries), 'a try without its question')
    check(not asked.exists() or asked.read_text() == text, 'other questions stand there')
    asked.write_text(text)
    a.questions = asked
    worker.execute(a)
