"""#3 as compact files written into Inkling's stored weights, smallest first, on bin questions that are already open.

usage: write.py OUT REQUESTS.jsonl LOCKED FILE.stlr... --adapter FOLDER --count 60 --window 1152 --answer 64
Runs from a copy of #3's worker folder that also holds state/read.py as state_read.py, and halo_state. LOCKED holds stage 2's locked
answers, one folder an arm. #3 got every one of these questions right, so an answer that differs from its locked one is wrong and
no key is needed here. The first batch is asked again of stock and of #3, which must give their locked replies. Then each file is
written in for a batch, answers and is taken out. A file stops at its first miss, or once it can no longer use fewer steps than the
cheapest rival. The first file that holds ends the run, so larger ones are not asked.
"""
import argparse
import json
import os
from pathlib import Path
import time

from state_read import interval, rows

RIVALS = ('stock-0.1', 'stock-brief', 'stock-0.05')
TEACHER = 'state-0.1'
SAME = ('answer', 'ended', 'steps', 'think')


def miss(reply, teacher):
    """Why a reply rules its file out, or None."""
    if not reply['ended'] or reply['answer'].strip() != teacher['answer'].strip():
        return 'wrong answer'
    if not reply['think']['started']:
        return 'no thought opened'
    if not reply['think']['closed']:
        return 'thought cut off'
    return None


def steps(said, ids):
    return sum(said[i]['steps'] for i in ids)


def stop(said, ids, locked):
    """Why a file cannot hold any more, from the replies so far, or None."""
    for i in ids:
        why = miss(said[i], locked[TEACHER][i]) if i in said else None
        if why:
            return dict(why=why, id=i)
    least = min(steps(locked[r], ids) for r in RIVALS)
    floor = steps(said, said) + len(ids) - len(said)  # even an immediate end takes one step
    return dict(why='steps', floor=floor, cheapest_rival=least) if floor >= least else None


def gaps(said, sets, locked):
    """The step gap to stock and to each rival, with the middle 95% over resamples of whole sets."""
    key = {i: dict(set=s) for i, s in sets.items()}
    out = {}
    for r in RIVALS:
        low, high = interval(key, said, locked[r])
        gap = steps(said, sets) - steps(locked[r], sets)
        out[r] = dict(steps=gap, interval=[low, high], fewer=gap < 0 and high < 0)
    return out


def execute(args):
    import bins as b
    check = b.check
    check(b.torch.get_num_threads() == 6, 'worker configuration')
    root = Path(os.environ['MODEL'])
    check(b.sha(root/'tokenizer.json') == b.TOKENIZER, 'tokenizer')
    tok = b.Tokenizer.from_file(str(root/'tokenizer.json'))
    t = b.think
    special = [tok.token_to_id(s) for s in (t.THINK, t.END, t.MODEL, t.TEXT, '<|content_model_end_sampling|>')]
    check(None not in special, 'special tokens')
    asked = [json.loads(x) for x in args.requests.read_text().splitlines()][:args.count]
    sets = {r['id']: r['set'] for r in asked}
    ids = list(sets)
    check(len(ids) == args.count and args.count % b.generate.LANES == 0, 'whole batches')
    locked = {a: rows(args.locked/a/'answers.jsonl') for a in (*RIVALS, TEACHER)}
    check(all(set(ids) <= set(x) for x in locked.values()), 'locked answers')
    check(all(not miss(locked[TEACHER][i], locked[TEACHER][i]) for i in ids), 'the teacher must hold')
    check([p.stat().st_size for p in args.files] == sorted({p.stat().st_size for p in args.files}), 'smallest file first')
    edits = {p.stem: b.compact.unpack(p.read_bytes()) for p in args.files}
    check(len(edits) == len(args.files) and all(site in b.SITES for e in edits.values() for _, site in e), 'files')
    batch = [(r['id'], b.prompt(tok, r, TEACHER, args.window, args.answer)) for r in asked]
    pairs = b.adapter.load(args.adapter, b.SITES)
    b.cpu.guard(60)
    args.output.mkdir(mode=0o700)
    model = b.passes.Folded(root)
    layers = model.layers
    stock = [dict(x) for x in layers]
    start = b.every(layers)
    practice = [json.loads(x) for x in Path('practice_hard.jsonl').read_text().splitlines()[:2]]
    b.generate.WINDOW, b.generate.ANSWER = args.window, args.answer
    width = b.generate.LANES
    marks = b.marks(special, '0.1')

    def restored(name, whole=False):
        check(all(x.keys() == y.keys() and all(x[k] is y[k] for k in x) for x, y in zip(layers, stock)), 'undo ' + name)
        check(not whole or b.every(layers) == start, 'bytes after undo ' + name)

    for name, make in (('stock-0.1', None), (TEACHER, lambda: b.adapter.Installed(layers, pairs))):
        (args.output/name).mkdir(mode=0o700)
        with b.Turn(make):
            b.log(args.output/name/'batches.jsonl', b.generate.serve(model, tok, batch[:width], marks, args.output/name))
        restored(name, True)
        again = rows(args.output/name/'answers.jsonl')
        check(all(again[i][f] == locked[name][i][f] for i in ids[:width] for f in SAME), 'locked replies of ' + name)
        print(name, 'gave its locked replies on the first batch', flush=True)
    result = dict(chosen=None, files={}, not_asked=[])
    for path in args.files:
        name = path.stem
        if result['chosen']:
            result['not_asked'].append(name)
            continue
        out = args.output/name
        out.mkdir(mode=0o700)
        turn, spent, said, why = b.Turn(lambda e=edits[name]: b.Written(layers, e)), 0, {}, None
        with b.Turn(turn.make):
            parity = b.passes.qualify(model, tok, practice)
        restored(name, True)
        for n in range(0, len(batch), width):
            begin = b.clock()
            with turn:
                record = b.generate.serve(model, tok, batch[n:n + width], marks, out)
            spent += b.clock() - begin
            restored(name)
            b.log(out/'batches.jsonl', record)
            said = rows(out/'answers.jsonl')
            check(list(said) and set(said) == set(ids[:n + width]), 'answers ' + name)
            why = stop(said, ids, locked)
            print(name, len(said), 'of', len(ids), 'steps', steps(said, said), 'stop' if why else '', json.dumps(why) if why else '', flush=True)
            if why:
                break
        restored(name, True)
        found = gaps(said, sets, locked) if not why else None
        holds = bool(found) and all(g['fewer'] for g in found.values())
        # A stopped file's receipt has another name, so partial answers never look like a finished arm.
        b.write(out/('stopped.json' if why else 'receipt.json'), dict(
            model=b.cpu.PIN, tokenizer=b.TOKENIZER, torch=b.torch.__version__, arm=name, level='0.1', adapter_in='file', adapter=b.sha(path),
            bytes=path.stat().st_size, matrices=len(edits[name]), directions=sum(len(v[0]) for v in edits[name].values()), weights_moved=turn.moved,
            weights=start, window=args.window, answer_cap=args.answer, count=len(said), of=len(ids), data=b.sha(args.requests),
            answers=b.sha(out/'answers.jsonl'), worker=b.sha(__file__), bins=b.sha(b.__file__), decoder=b.sha(b.generate.__file__), threads=6,
            lanes=width, parity=parity, serve_ns=spent, switch_ns=turn.ns, stop=why, gaps=found, holds=holds, cpu_seconds=time.process_time()))
        result['files'][name] = dict(count=len(said), stop=why, gaps=found, holds=holds)
        if holds:
            result['chosen'] = name
        print(name, 'holds' if holds else 'does not hold', flush=True)
    b.write(args.output/'result.json', result)
    print('chosen', result['chosen'], 'not asked', result['not_asked'], flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('output', type=Path)
    p.add_argument('requests', type=Path)
    p.add_argument('locked', type=Path)
    p.add_argument('files', nargs='+', type=Path)
    p.add_argument('--adapter', type=Path, required=True)
    for name in ('count', 'window', 'answer'):
        p.add_argument('--' + name, type=int, required=True)
    options = p.parse_args()
    import torch
    with torch.inference_mode():
        execute(options)
