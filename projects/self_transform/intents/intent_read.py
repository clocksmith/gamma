"""SCREEN.md's three uses of stock Inkling. usage: intent_read.py ARM OUT QUESTIONS.jsonl [--count]     ARM is once, thought or states

QUESTIONS comes from screen.py: an id and a text on each line, and no label of the 32. Runs on the processor, from the folder that holds the pinned files.
MODEL is the checkpoint folder. `once` and `thought` read what all prompts share once, then answer side by side (shared.py). `states` reads each message
alone and keeps the state at the last token of its prompt, from which Inkling would start its reply.
"""
import argparse
from hashlib import sha256
import inspect
import json
import os
from pathlib import Path
import resource
import time

import numpy
from tokenizers import Tokenizer
import torch

import cpu
import generate
import passes
import quick
import shared
import think
from common import check, clock, sha, write
from cost import marks
from inkling import TOKENIZER

LEVEL, WINDOW, ANSWER, LANES, THOUGHT = '0.2', 3072, 8, 12, dict(once=0, thought=600)


def capped(most):
    """shared.serve with a limit on the thought. At the limit it closes the thought and asks for the answer, as it does at the window's end."""
    source, old = inspect.getsource(shared.serve), 'room=generate.WINDOW - len(ids) - most - 6)'
    check(source.count(old) == 1, 'the answer loop')
    scope = dict(vars(shared))
    exec(compile(source.replace(old, f'room=min({most}, generate.WINDOW - len(ids) - most - 6))'), 'serve', 'exec'), scope)
    return scope['serve']


def prompts(tok, rows, arm):
    room = ANSWER + THOUGHT.get(arm, 0)
    return [(r['id'], quick.prompt(tok, dict(id=r['id'], messages=[dict(role='user', content=r['text'])]), LEVEL, WINDOW, room)) for r in rows]


def answers(model, tok, special, ready, arm, out):
    shelf, serve, spent = shared.Shelf(ready, {i: 0 for i, _ in ready}), capped(THOUGHT[arm]), dict(steps=0, read_alone=0, decode_ns=0, prefill_ns=0)
    generate.WINDOW, generate.ANSWER = WINDOW, ANSWER
    warm = shared.warm(model, shelf, shared.ends(ready, shelf.group))  # one prompt, because all share one opening
    for n in range(0, len(ready), LANES):
        record = serve(model, tok, ready[n:n + LANES], shelf, marks(special, '0') if arm == 'once' else special, out)
        for key, name in dict(steps='steps', read_alone='asked', decode_ns='decode_ns', prefill_ns='prefill_ns').items():
            spent[key] += record[name]
        print(arm, min(n + LANES, len(ready)), '/', len(ready), spent, flush=True)
    return dict(spent, read_once=shelf.read_tokens, warm=warm, answers=sha(out/'answers.jsonl'))


def states(model, ready, out):
    begin, kept = clock(), []
    for n, (_, ids) in enumerate(ready, 1):
        kept.append(model.read(ids)[-1].numpy().astype('float32'))
        if n % 100 == 0 or n == len(ready):
            print('states', n, '/', len(ready), 'seconds', round((clock() - begin)/1e9, 1), flush=True)
    numpy.save(out/'states.npy', numpy.stack(kept))
    return dict(read_alone=sum(len(p) for _, p in ready), read_ns=clock() - begin, states=sha(out/'states.npy'))


@torch.inference_mode()
def execute(args):
    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT, quick.STOP)]
    check(all(x is not None for x in special), 'special tokens')
    lines = lambda name: [json.loads(x) for x in Path(name).read_text().splitlines()]
    rows = lines(args.questions)
    check(len({r['id'] for r in rows}) == len(rows) > 1 and all(set(r) == {'id', 'text'} for r in rows), 'questions')
    ready = prompts(tok, rows, args.arm)
    total, once = sum(len(p) for _, p in ready), 0 if args.arm == 'states' else shared.common([p for _, p in ready])
    print(args.arm, len(rows), 'questions, longest prompt', max(len(p) for _, p in ready), 'read once', once, 'read alone', total - once*len(rows), flush=True)
    if args.count:
        return
    cpu.guard(60)
    check(torch.get_num_threads() == 6, 'worker configuration')
    data, modules = sha(args.questions), quick.engine()
    args.output.mkdir(mode=0o700)
    model = passes.Folded(root)
    start = quick.every(model.layers)
    parity = shared.qualify(model, tok, lines('practice_hard.jsonl')[:2])
    far = None if args.arm == 'states' else generate.past_window(model, tok, lines('practice.jsonl'))
    print('the reader equals the pinned one', parity, 'past 1,024', far, flush=True)
    found = states(model, ready, args.output) if args.arm == 'states' else answers(model, tok, special, ready, args.arm, args.output)
    check(quick.every(model.layers) == start and sha(args.questions) == data and modules.items() <= quick.engine().items(), 'a file or a weight changed during the run')
    write(args.output/'receipt.json', dict(
        found, arm=args.arm, model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, level=LEVEL, opened=args.arm == 'once', thought_cap=THOUGHT.get(args.arm), window=WINDOW, answer_cap=ANSWER,
        lanes=LANES, count=len(rows), data=data, weights=start, parity=parity, far=far, threads=torch.get_num_threads(), modules=quick.engine(), cpu_seconds=time.process_time(),
        peak_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024, prompts=sha256(''.join(str(p) for _, p in ready).encode()).hexdigest()))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('arm', choices=('once', 'thought', 'states'))
    p.add_argument('output', type=Path)
    p.add_argument('questions', type=Path)
    p.add_argument('--count', action='store_true', help='print the prompt sizes and stop before the model loads')
    execute(p.parse_args())
