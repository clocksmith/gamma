"""PLAN.md's four ways to ask stock Inkling for the same repairs, in turns of twelve questions. usage: worker.py OUT QUESTIONS.jsonl [--count]

QUESTIONS are build.py's: an id, the task, the broken code and three solved repairs. No answer key enters this process.
Runs on the processor, from the folder that holds round 2's engine. MODEL is the checkpoint folder.
"""
import argparse
from hashlib import sha256
import inspect
import json
import os
from pathlib import Path
import time

from tokenizers import Tokenizer
import torch

import cpu
import generate
import passes
import quick
import shared
import think
from common import check, clock, log, sha, write
from cost import marks, rotation
from inkling import TOKENIZER

LEVEL, WINDOW, ANSWER, BRIEF = '0.2', 3072, 400, 160
ASK = generate.ASK  # the words of the earlier shader tests
SHORT = ' First say in one or two sentences what is wrong.'
FREE = WINDOW  # a thought may fill the window, as before
# whether it sees the three solved repairs, whether the answer is opened so that it cannot think, and the most tokens a thought may take
ARMS = dict(once=(False, True, 0), shown=(True, True, 0), brief=(True, False, BRIEF), think=(False, False, FREE))


def capped():
    source = inspect.getsource(generate.serve)
    old = "lane['room'] = WINDOW - len(ids) - ANSWER - 6"
    check(source.count(old) == 1, 'the answer loop')
    exec(compile(source.replace(old, f"lane['room'] = min(MOST, {old.split(' = ')[1]})"), 'serve', 'exec'), vars(generate))


def prompt(tok, row, arm):
    shown, opened, most = ARMS[arm]
    ask = lambda x: ASK.format(spec=x['spec'], code=x['code']) + (SHORT if arm == 'brief' else '')
    before = [dict(question=ask(x), thought=x['thought'] if arm == 'brief' else None, answer=f"```wgsl\n{x['answer']}\n```") for x in row['shown']] if shown else []
    return quick.prompt(tok, dict(id=row['id'], messages=[dict(role='user', content=ask(row))]), LEVEL, WINDOW, ANSWER + min(most, 1200), before)


@torch.inference_mode()
def execute(args):
    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT, quick.STOP)]
    check(all(x is not None for x in special), 'special tokens')
    rows = [json.loads(x) for x in args.questions.read_text().splitlines()]
    check(rows and len({r['id'] for r in rows}) == len(rows) and all(set(r) == {'id', 'spec', 'code', 'shown'} and len(r['shown']) == 3 for r in rows), 'questions')
    ready = {a: [(r['id'], prompt(tok, r, a)) for r in rows] for a in ARMS}
    print(len(rows), 'questions, longest prompt', {a: max(len(p) for _, p in x) for a, x in ready.items()}, 'to read', {a: sum(len(p) for _, p in x) for a, x in ready.items()}, flush=True)
    if args.count:
        return
    cpu.guard(60)
    check(torch.get_num_threads() == 6, 'worker configuration')
    data, modules = sha(args.questions), quick.engine()
    args.output.mkdir(mode=0o700)
    capped()
    generate.WINDOW, generate.ANSWER = WINDOW, ANSWER
    model = passes.Folded(root)
    start = quick.every(model.layers)
    lines = lambda name: [json.loads(x) for x in Path(name).read_text().splitlines()]
    parity = shared.qualify(model, tok, lines('practice_hard.jsonl')[:2])
    print('the reader equals the pinned one', parity, 'past 1,024', generate.past_window(model, tok, lines('practice.jsonl')), flush=True)  # the same text in every run
    spent, steps, orders, forced = dict.fromkeys(ARMS, 0), dict.fromkeys(ARMS, 0), [], marks(special, '0')
    for a in ARMS:
        (args.output/a).mkdir(mode=0o700)
    for n in range(0, len(rows), generate.LANES):
        orders.append(rotation(list(ARMS), n // generate.LANES))
        for a in orders[-1]:
            generate.MOST, begin = ARMS[a][2], clock()
            record = generate.serve(model, tok, ready[a][n:n + generate.LANES], forced if ARMS[a][1] else special, args.output/a)
            spent[a] += clock() - begin
            steps[a] += record['steps']
            log(args.output/a/'batches.jsonl', record)
            print(a, min(n + generate.LANES, len(rows)), '/', len(rows), 'steps', steps[a], flush=True)
    check(quick.every(model.layers) == start and sha(args.questions) == data and modules.items() <= quick.engine().items(), 'a file or a weight changed during the run')
    for a, (shown, opened, most) in ARMS.items():
        out = args.output/a
        write(out/'receipt.json', dict(
            model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, arm=a, level=LEVEL, shown=shown, opened=opened, thought_cap=most, window=WINDOW, answer_cap=ANSWER,
            count=len(rows), data=data, weights=start, answers=sha(out/'answers.jsonl'), steps=steps[a], serve_ns=spent[a], orders=orders, parity=parity,
            lanes=generate.LANES, threads=torch.get_num_threads(), modules=quick.engine(), cpu_seconds=time.process_time(),
            prompts=sha256(''.join(str(p) for _, p in ready[a]).encode()).hexdigest()))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('questions', type=Path)
    p.add_argument('--count', action='store_true', help='print the prompt sizes and stop before the model loads')
    execute(p.parse_args())
