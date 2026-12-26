"""Puts the authors' sets together: leaves out what comes near a tested puzzle, asks for blind judges, then writes the training rows.

usage: build.py --looked DATA POOL.json                 writes DATA/near.jsonl and arms.json: every tested puzzle after the eight solved puzzles that look most like it
       build.py --near SET.json... -o POOL.json        leaves out near ones and repeats, and writes POOL-judge-1.json and -2.json without answers
       build.py --rows POOL.json JUDGED.json... -o FOLDER   keeps a puzzle if its judge named the author's word; writes train.jsonl and held.jsonl
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import cheap

HELD = 48
draw = lambda *x: sha256('/'.join(map(str, x)).encode()).hexdigest()
low = lambda words: {w.lower() for w in words}


def near(files, out):
    """Near: three words in common with a tested puzzle, or four with an earlier one."""
    tested = [low(p['words']) for s in 'cd' for p in json.loads((HERE.parent/'evidence'/s/'authored.json').read_text())['puzzles']]
    kept, why = [], Counter()
    for n, f in enumerate(files, 1):
        for i, p in enumerate(json.loads(Path(f).read_text())['puzzles'], 1):
            words = low(p['words'])
            if any(len(words & t) >= 3 for t in tested):
                why['near a tested puzzle'] += 1
            elif any(len(words & low(q['words'])) >= 4 for q in kept):
                why['near an earlier one'] += 1
            else:
                kept.append(dict(id=f's{n}-{i:03d}', **p))
    kept.sort(key=lambda p: draw('judge', p['id']))
    out.write_text(json.dumps(dict(puzzles=kept), indent=0) + '\n')
    for k in (0, 1):
        out.with_name(f'{out.stem}-judge-{k + 1}.json').write_text(json.dumps([dict(id=p['id'], words=p['words']) for p in kept[k::2]], indent=0) + '\n')
    print(len(kept), 'kept;', dict(why))


def rows(pool, judged, out):
    said = {i: j for f in judged for i, j in json.loads(Path(f).read_text()).items()}
    puzzles = json.loads(Path(pool).read_text())['puzzles']
    if {p['id'] for p in puzzles} != set(said):
        raise ValueError('a puzzle without a judge')
    good = sorted((p for p in puzzles if said[p['id']]['answer'] == p['answer']), key=lambda p: draw('held', p['id']))
    out.mkdir(exist_ok=True)
    ask = lambda words: cheap.PLAIN.format(words=', '.join(words))
    mixed = lambda p, epoch: sorted(p['words'], key=lambda w: draw('order', epoch, p['id'], w))
    write = lambda name, found: (out/name).write_text(''.join(json.dumps(r) + '\n' for r in found))
    write('held.jsonl', [dict(case=p['id'], ask=ask(p['words']), answer=p['answer']) for p in good[:HELD]])
    write('train.jsonl', [dict(case=p['id'], epoch=e, ask=ask(mixed(p, e)), answer=p['answer']) for e in (1, 2) for p in good[HELD:]])
    print(len(puzzles), 'puzzles, judge and author agree on', len(good), '; held', HELD, '; kinds', dict(Counter(p['kind'] for p in good)), 'levels', dict(Counter(p['level'] for p in good)))


def parts(words):
    """What two puzzles may have in common: whole words count 4, and the first and last three letters of a word 1."""
    found = Counter({w: 4 for w in low(words)})
    found.update({x for w in low(words) for x in ('^' + w[:3], w[-3:] + '$')})
    return found


def looked(data, pool):
    """Every solved puzzle that the LoRA learned from or was chosen by may be looked up. No answer to a tested puzzle is used."""
    known = {json.loads(x)['case'] for name in ('train.jsonl', 'held.jsonl') for x in (data/name).read_text().splitlines()}
    solved = [(p, parts(p['words'])) for p in json.loads(Path(pool).read_text())['puzzles'] if p['id'] in known]
    out = []
    for r in map(json.loads, (data/'requests.jsonl').read_text().splitlines()):
        ask = r['messages'][0]['content']
        head, tail = ask.split('belong.\n\n')
        mine = parts(tail.split('\n')[0].split(', '))
        best = sorted(solved, key=lambda x: (-sum((mine & x[1]).values()), draw('looked', r['id'], x[0]['id'])))[:8]
        shown = ''.join(f"{', '.join(p['words'])}\nAnswer: {p['answer']}\n\n" for p, _ in reversed(best))
        out.append(dict(id=r['id'], messages=[dict(role='user', content=f'{head}belong.\n\nSolved puzzles:\n\n{shown}Now this one. {head}belong.\n\n{tail}')]))
    (data/'near.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in out))
    (data/'arms.json').write_text(json.dumps(dict(near=dict(requests='near.jsonl', level='low', examples=False, prefill=True, room=0))) + '\n')


if __name__ == '__main__':
    if sys.argv[1] == '--looked':
        looked(Path(sys.argv[2]), sys.argv[3])
        raise SystemExit
    at = sys.argv.index('-o')
    if sys.argv[1] == '--near':
        near(sys.argv[2:at], Path(sys.argv[at + 1]))
    else:
        rows(sys.argv[2], sys.argv[3:at], Path(sys.argv[at + 1]))
