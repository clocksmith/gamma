"""Count sealed tasks that resemble a training helper, and write the training rows without those helpers.

python3 overlap.py SEALED_FOLDER FIT.jsonl PRIVATE_CLEAN.jsonl   Prints counts only. The clean rows stay private until the set's last
use: comparing them with FIT.jsonl would show what the sealed tasks are about.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SMALL = set('a an the of to in is it and or as by for from with at if be x y return returns that this its'.split())


def words(text):
    return {w for w in re.findall(r'[a-z]+|\d+', text.lower()) if w not in SMALL}


def shape(code):
    """Runs of five code tokens after the signature, with every name replaced by n."""
    body = code[code.index('{'):]
    keep = {'for', 'while', 'loop', 'if', 'else', 'return', 'let', 'var', 'select', 'min', 'max', 'clamp', 'abs', 'floor', 'fract', 'dot', 'length'}
    tokens = [t if not t[0].isalpha() or t in keep else 'n' for t in re.findall(r'[A-Za-z_]\w*|0x[0-9a-f]+|\d+(?:\.\d+)?|\S', body)]
    return {tuple(tokens[i:i + 5]) for i in range(len(tokens) - 4)}


def same(a, b):
    return len(a & b) / max(1, len(a | b))


def near(task, helper, spec=.4, code=.5):
    """Same name, or enough shared words in the request, or enough shared structure in the answer."""
    return (task['name'] == helper['name'] or same(words(task['spec']), words(helper['spec'])) >= spec
            or same(shape(task['good']), shape(helper['good'])) >= code)


def split(sealed, helpers):
    """Helpers are dropped at a looser limit than the one used to call a task near."""
    drop = {h['name'] for h in helpers if any(near(t, h, .3, .4) for t in sealed)}
    kept = [h for h in helpers if h['name'] not in drop]
    return drop, dict(tasks=len(sealed), helpers=len(helpers), dropped=len(drop),
                      near_before=sum(any(near(t, h) for h in helpers) for t in sealed),
                      near_after=sum(any(near(t, h) for h in kept) for t in sealed))


if __name__ == '__main__':
    folder, fit, clean = map(Path, sys.argv[1:4])
    digest = next(x.split()[0] for x in (HERE/'TASKS.sha256').read_text().splitlines() if x.endswith('tasks.mjs'))
    if sha256((folder/'tasks.mjs').read_bytes()).hexdigest() != digest:
        raise SystemExit('not the registered set')
    r = subprocess.run(['node', '-e', "import('./tasks.mjs').then(m=>console.log(JSON.stringify(m.tasks.map(t=>({name:t.name,spec:t.spec,good:t.good})))))"],
                       cwd=folder, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit('cannot read the set, its message is withheld')
    rows = [json.loads(x) for x in fit.read_text().splitlines()]
    helpers = {x['case'].rsplit('-', 1)[0]: x for x in rows}
    drop, counts = split(json.loads(r.stdout), [dict(name=k, spec=v['spec'], good=v['answer']) for k, v in helpers.items()])
    kept = [x for x in rows if x['case'].rsplit('-', 1)[0] not in drop]
    with clean.open('x') as f:
        f.writelines(json.dumps(x) + '\n' for x in kept)
    clean.chmod(0o600)
    print(json.dumps(dict(counts, rows=len(rows), rows_kept=len(kept), clean=sha256(clean.read_bytes()).hexdigest())))
