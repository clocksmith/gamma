"""Post hoc error localization on the existing decoded strings only."""
from pathlib import Path
import json
import re
import sys

from recount import RAW, ST14, digest, read, require

sys.path.insert(0, str(ST14))
from score import language, evaluate


def inspect(root):
    sem, _ = language()
    data = root / 'st14-inkling' / 'data'
    prompts, keys = data / 'dev-prompts.json', data / 'dev-keys.json'
    train = data / 'train-prompts.json'
    hashes = {name:h for h,name in map(str.split, (ST14/'TASKS.sha256').read_text().splitlines())}
    for file in (prompts, keys, train):
        require(digest(file) == hashes[file.name], 'input')
    answers = read(keys)
    examples = {p['name'] for p in read(train)[:4]}
    names = {p['id']: p['name'] for p in read(prompts)}
    require(examples.isdisjoint(names.values()), 'ambiguous demonstration')
    for label, run, arm in [('Prompt', 'ordinary01', 'shots2'), ('Saved', 'exit01', 'twice'),
                            ('Scalar', 'fit01', 'scalar'), ('Angle', 'fit01', 'angle')]:
        grade = read(RAW/f'{run}_{arm}.score.json')
        path = root / 'st15-inkling' / run / (arm + '.predictions')
        require(grade['sha256']['predictions'] == digest(path), 'origin')
        stats = {}
        for k, item in read(path).items():
            text = item['text']
            name = names[k]
            head = re.match(r'\s*fn\s+([a-zA-Z_]\w*)', text)
            original = grade['items'][k]
            if item['ended']:
                require(evaluate(sem, name, text, answers[k]) ==
                        (original['native_grammar'], original['native_grid']), 'replay')
            _, brace, body = text.partition('{')
            good, count = False, 0
            if item['ended'] and brace:
                good, count = evaluate(sem, name, f'fn {name}(a, b) '+brace+body, answers[k])
            stats[k] = [bool(head), bool(head and head[1] == name),
                        bool(head and head[1] in examples), good, count]
        print(json.dumps(dict(run=run, arm=arm, label=label, stats=stats,
                              hash=digest(path)), sort_keys=True, separators=(',', ':')))


def report():
    print('# Replacing just the declaration after generation\n')
    print('| Arm | Starts fn + identifier | Right name | Example name | Native | Parses with declaration | Solved with declaration |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for r in map(json.loads, (RAW/'headers.jsonl').read_text().splitlines()):
        g = read(RAW/f"{r['run']}_{r['arm']}.score.json")
        require(g['sha256']['predictions'] == r['hash'] and g['items'].keys() == r['stats'].keys(), 'grade')
        for k, (_, right, example, ok, count) in r['stats'].items():
            require(not (right and example) and 0 <= count <= 324 and
                    (g['items'][k]['ended'] or not ok) and (ok or count == 0), 'body')
        fn, right, example, good, hits = zip(*r['stats'].values())
        print(f"| {r['label']} | {sum(fn)} | {sum(right)} | {sum(example)} | "
              f"{g['totals']['pass_native']} | {sum(good)} | {hits.count(324)} |")


if __name__ == '__main__':
    inspect(Path(sys.argv[1])) if len(sys.argv) == 2 else report()
