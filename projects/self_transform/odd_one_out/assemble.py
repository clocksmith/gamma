"""Give puzzles ids, hand them to judges without answers, then keep the ones both judges solved as the author did."""
import json
from pathlib import Path
import sys

from validate import KINDS, RULE

sys.path.insert(0, str(Path(__file__).resolve().parent.parent/'helper_screen'))
from common import compact  # noqa: E402


def named(authored, letter):
    """One id per puzzle: the set letter, the kind's number, then the puzzle's place within its kind."""
    seen, rows = dict.fromkeys(KINDS, 0), []
    for p in authored['puzzles']:
        seen[p['kind']] += 1
        rows.append((f"{letter}{KINDS.index(p['kind']) + 1:02d}-{seen[p['kind']]:02d}", p))
    return rows


def blind(authored, letter):
    return [dict(id=rid, words=p['words']) for rid, p in named(authored, letter)]


def assemble(authored, judges, letter, earlier=()):
    kept, removed = [], []
    known = {frozenset(r['options']) for r in earlier}
    for rid, p in named(authored, letter):
        verdicts = [j.get(rid, {}).get('answer', 'missing') for j in judges]
        if frozenset(p['words']) in known:
            removed.append(dict(id=rid, author=p['answer'], judges='same five words as an earlier set'))
        elif all(v == p['answer'] for v in verdicts):
            kept.append(dict(id=rid, options=p['words'], rule=RULE, item=', '.join(p['words']), answer=p['answer'],
                             level=p['level']))
        else:
            removed.append(dict(id=rid, author=p['answer'], judges=verdicts))
    # One puzzle per kind in turn, so a partial run still covers every kind.
    kept.sort(key=lambda r: (int(r['id'].split('-')[1]), r['id']))
    return kept, removed


if __name__ == '__main__':
    if sys.argv[1] == 'blind':
        print(json.dumps(blind(json.loads(Path(sys.argv[2]).read_text()), sys.argv[3]), indent=1))
        sys.exit()
    letter, authored, out, *judged = [a for a in sys.argv[1:] if not a.startswith('--earlier=')]
    earlier = [json.loads(line) for a in sys.argv[1:] if a.startswith('--earlier=')
               for line in Path(a.split('=', 1)[1]).read_text().splitlines()]
    kept, removed = assemble(json.loads(Path(authored).read_text()), [json.loads(Path(j).read_text()) for j in judged],
                             letter, earlier)
    out = Path(out)
    out.mkdir(parents=True)
    (out/'authored.json').write_bytes(Path(authored).read_bytes())
    for n, j in enumerate(judged, 1):
        (out/f'judged-{n}.json').write_bytes(Path(j).read_bytes())
    (out/'removed.json').write_text(json.dumps(removed, indent=1, sort_keys=True) + '\n')
    (out/'key.json').write_text(json.dumps({r['id']: r['answer'] for r in kept}, indent=1, sort_keys=True) + '\n')
    (out/'levels.json').write_text(json.dumps({r['id']: r['level'] for r in kept}, indent=1, sort_keys=True) + '\n')
    with (out/'requests.jsonl').open('x') as file:
        for r in kept:
            file.write(compact({k: r[k] for k in ('id', 'options', 'rule', 'item')}))
    print(json.dumps(dict(puzzles=len(kept), removed=len(removed), judges=len(judged))))
