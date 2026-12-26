"""Marks one step's answers and applies PLAN.md's first rule. usage: read.py AUTHOR KEY.json RUN HASHES      AUTHOR holds desk.py. HASHES is ANSWERS.sha256, published before"""
from hashlib import sha256
import json
from pathlib import Path
import sys

AT_ONCE, ENOUGH = ('rules', 'short', 'rules_shown', 'short_shown'), 30

if __name__ == '__main__':
    author, key, run, hashes = map(Path, sys.argv[1:])
    sys.path.insert(0, str(author.resolve()))
    import desk
    key, pinned, table = json.loads(key.read_text()), dict(reversed(x.split()) for x in hashes.read_text().splitlines()), {}
    for folder in sorted(x for x in run.iterdir() if x.is_dir() and x.name != 'lora'):
        path = folder/'answers.jsonl'
        if pinned[f'{run.name}/{folder.name}'] != sha256(path.read_bytes()).hexdigest():
            raise SystemExit(f'{folder.name}: not the answers whose hash was published')
        rows = [json.loads(x) for x in path.read_text().splitlines()]
        said = {r['id']: desk.read(r['answer']) for r in rows}
        table[folder.name] = dict(asked=len(rows), right=sum(said[i] == key[i] for i in said), no_object=sum(x is None for x in said.values()), **{f'{f}_wrong': sum(bool(x) and x[f] != key[i][f] for i, x in said.items()) for f in ('action', 'fee', 'sign')},
                                  thoughts=sum(bool(r['think']['started']) for r in rows), cut=sum(not r['ended'] for r in rows), written=sum(r['steps'] for r in rows), read=sum(r['prompt_tokens'] for r in rows))
    if set(AT_ONCE) <= set(table) and all(table[a]['asked'] == 32 for a in AT_ONCE):
        if any(table[a]['thoughts'] for a in AT_ONCE):
            raise SystemExit('an answer at once began with a thought')
        best = max(table[a]['right'] for a in AT_ONCE)
        table['said'] = 'closed: a prompt does it at once' if best >= ENOUGH else 'go on: train a LoRA'
    print(json.dumps(table, indent=1))
