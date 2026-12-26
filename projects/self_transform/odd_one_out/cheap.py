"""CHEAP.md: do solved puzzles in the prompt give stock Inkling what its thought gives? No answer may begin with a thought.

usage: cheap.py --make QUESTIONS.jsonl SHOTS.json      from the published puzzles; the questions hold no answer
       cheap.py OUT QUESTIONS.jsonl SHOTS.json         on Jupiter, from the folder that holds round 2's engine. MODEL is the checkpoint folder
       cheap.py --read RUN                             marks RUN/<arm>/answers.jsonl, whose hashes stand in CHEAP.sha256, and applies the rule
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
import time

HERE, LEVEL, WINDOW, ANSWER = Path(__file__).parent, '0.2', 1024, 48
PLAIN = 'Four of the five words share a category. Name the word that does not belong.\n\n{words}\n\nReply with that word only.'
NAMED = 'Four of the five words share a category. Name the word that does not belong.\n\n{words}\n\nReply with the category in a few words, a colon, and then the word that does not belong.'
ARMS = dict(once=(PLAIN, False), shown=(PLAIN, True), told=(NAMED, False), named=(NAMED, True))  # the request, and whether eight solved puzzles stand before it
MIX = dict(easy=2, medium=3, hard=3)
THOUGHT, ENOUGH, ROOM = 219, 215, 204


def lines(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines()]


def make(questions, shots):
    """Set C is shown puzzles of set D, and D puzzles of C, drawn by hash, so that no set sees its own."""
    rows, solved = [], {}
    for s in 'cd':
        folder = HERE/'evidence'/s
        mine, key, level = lines(folder/'requests.jsonl'), json.loads((folder/'key.json').read_text()), json.loads((folder/'levels.json').read_text())
        category = {tuple(p['words']): p['category'] for p in json.loads((folder/'authored.json').read_text())['puzzles']}
        rows += [dict(id=r['id'], set=s, words=', '.join(r['options'])) for r in mine]
        drawn = sorted(mine, key=lambda r: sha256(('odd-cheap-1' + r['id']).encode()).hexdigest())
        solved[s] = [dict(id=r['id'], words=', '.join(r['options']), category=category[tuple(r['options'])], answer=key[r['id']]) for l, n in MIX.items() for r in [r for r in drawn if level[r['id']] == l][:n]]
        solved[s].sort(key=lambda r: sha256(('order' + r['id']).encode()).hexdigest())
    Path(questions).write_text(''.join(json.dumps(r) + '\n' for r in rows))
    Path(shots).write_text(json.dumps(dict(c=solved['d'], d=solved['c']), indent=1) + '\n')


def picked(text, words):
    """The word an answer names, or None if it names none or several. What stands after the last colon decides, or else, as in "bread: not a drink", the whole answer."""
    for part in (text.rsplit(':', 1)[-1], text):
        found = {w for w in words if re.search(rf'(?<![\w-]){re.escape(w)}(?![\w-])', part, re.I)}
        if found:
            return found.pop() if len(found) == 1 else None
    return None


def verdict(right):
    best = max(right[a] for a in ('shown', 'told', 'named'))
    return 'enough: the prompt gives what the thought gives' if best >= ENOUGH else 'room: a LoRA for the cost of the thought may be planned' if best <= ROOM else 'too little room to show'


def read(run):
    pinned = dict(reversed(x.split()) for x in (HERE/'CHEAP.sha256').read_text().splitlines())
    told, receipt = {}, json.loads((Path(run)/'receipt.json').read_text())
    if (receipt['level'], receipt['window'], receipt['answer_cap'], receipt['count']) != (LEVEL, WINDOW, ANSWER, 236):
        raise ValueError('another setting than the plan names')
    for a in ARMS:
        path = Path(run)/a/'answers.jsonl'
        if not pinned[f'{a}/answers.jsonl'] == receipt['answers'][a] == sha256(path.read_bytes()).hexdigest():
            raise ValueError('not the answers whose hashes were published')
        said, sets, none, steps = {r['id']: r for r in lines(path)}, {}, 0, 0
        if len(said) != 236 or any(r['think']['started'] for r in said.values()):
            raise ValueError('answers are missing, or one began with a thought')
        for s in 'cd':
            key = json.loads((HERE/'evidence'/s/'key.json').read_text())
            choice = {r['id']: picked(said[r['id']]['answer'], r['options']) for r in lines(HERE/'evidence'/s/'requests.jsonl')}
            sets[s] = sum(choice[i] == key[i] for i in choice)
            none += sum(x is None for x in choice.values())
            steps += sum(said[i]['steps'] for i in choice)
        told[a] = dict(right=sum(sets.values()), **sets, names_no_single_word=none, cut=sum(not r['ended'] for r in said.values()), steps=steps, prompt_tokens=sum(r['prompt_tokens'] for r in said.values()))
    print(json.dumps(dict(verdict=verdict({a: x['right'] for a, x in told.items()}), arms=told), indent=1))


def execute(out, questions, shots):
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

    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT, quick.STOP)]
    rows, solved = lines(questions), json.loads(Path(shots).read_text())
    check(len({r['id'] for r in rows}) == len(rows) and all(set(r) == {'id', 'set', 'words'} for r in rows), 'questions')
    ready, group = {}, {r['id']: 'cd'.index(r['set']) for r in rows}
    for a, (ask, shown) in ARMS.items():
        reply = (lambda p: f"{p['category']}: {p['answer']}") if ask is NAMED else (lambda p: p['answer'])
        before = {s: [dict(question=ask.format(words=p['words']), thought=None, answer=reply(p)) for p in solved[s]] if shown else [] for s in 'cd'}
        ready[a] = [(r['id'], quick.prompt(tok, dict(id=r['id'], messages=[dict(role='user', content=ask.format(words=r['words']))]), LEVEL, WINDOW, ANSWER, before[r['set']])) for r in rows]
    print(len(rows), 'puzzles, longest prompt', {a: max(len(p) for _, p in x) for a, x in ready.items()}, flush=True)
    if out == '--count':
        return
    out = Path(out)
    with torch.inference_mode():
        cpu.guard(60)
        check(torch.get_num_threads() == 6, 'worker configuration')
        data, modules = [sha(x) for x in (questions, shots)], quick.engine()
        out.mkdir(mode=0o700)
        generate.WINDOW, generate.ANSWER = WINDOW, ANSWER
        model = passes.Folded(root)
        start = quick.every(model.layers)
        parity = shared.qualify(model, tok, lines('practice_hard.jsonl')[:2])
        shelf, gaps, spent, steps, orders = {}, {}, dict.fromkeys(ARMS, 0), dict.fromkeys(ARMS, 0), []
        for a in ARMS:
            (out/a).mkdir(mode=0o700)
            gaps[a], shelf[a] = shared.warm(model, shared.Shelf(ready[a], group), shared.ends(ready[a], group)), shared.Shelf(ready[a], group)
        for n in range(0, len(rows), think.LANES):
            orders.append(rotation(list(ARMS), n // think.LANES))
            for a in orders[-1]:
                begin = clock()
                record = shared.serve(model, tok, ready[a][n:n + think.LANES], shelf[a], marks(special, '0'), out/a)
                spent[a] += clock() - begin
                steps[a] += record['steps']
                log(out/a/'batches.jsonl', record)
                print(a, min(n + think.LANES, len(rows)), '/', len(rows), 'steps', steps[a], flush=True)
        check(quick.every(model.layers) == start and data == [sha(x) for x in (questions, shots)] and modules.items() <= quick.engine().items(), 'a file or a weight changed during the run')
        write(out/'receipt.json', dict(model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, level=LEVEL, window=WINDOW, answer_cap=ANSWER, count=len(rows), data=data, modules=modules, weights=start,
              parity=parity, shared_gap=gaps, steps=steps, serve_ns=spent, orders=orders, answers={a: sha(out/a/'answers.jsonl') for a in ARMS}, cpu_seconds=time.process_time()))


if __name__ == '__main__':
    if sys.argv[1] == '--make':
        make(*sys.argv[2:])
    elif sys.argv[1] == '--read':
        read(sys.argv[2])
    else:
        execute(*sys.argv[1:])
