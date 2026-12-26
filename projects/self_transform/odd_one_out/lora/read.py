"""PLAN.md's rule. usage: read.py RUN      RUN is quick.py's folder. Beside this file, ASK.sha256 names what was asked and ANSWERS.sha256 the answers, both pushed first."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import cheap

ARMS, SHORT = ('stock', 'few', 'near', 'lora'), 4  # the LoRA may write this many tokens for each puzzle on average, so that no thought hides in its answer


def verdict(right, near=0, short=True):
    if right <= 204 or not short:
        return 'closed: a prompt gets nearly as much' if short else 'closed: it writes too much'
    if near >= 215:
        return 'closed: looked-up puzzles are enough'
    return 'a blind test on new puzzles' if right >= 215 else 'one second LoRA with twice the puzzles'


def main(run):
    pinned = dict(reversed(x.split()) for x in (HERE/'ANSWERS.sha256').read_text().splitlines())
    made = dict(reversed(x.split()) for x in (HERE/'ASK.sha256').read_text().splitlines())
    options, key, level, same = {}, {}, {}, set()
    for s in 'cd':
        folder = HERE.parent/'evidence'/s
        options |= {r['id']: r['options'] for r in cheap.lines(folder/'requests.jsonl')}
        key |= json.loads((folder/'key.json').read_text())
        level |= json.loads((folder/'levels.json').read_text())
    right, told = {}, {}
    for a in ARMS:
        path, receipt = run/a/'answers.jsonl', json.loads((run/a/'receipt.json').read_text())
        said = {r['id']: r for r in cheap.lines(path)}
        if not pinned[f'{a}/answers.jsonl'] == receipt['answers'] == sha256(path.read_bytes()).hexdigest():
            raise ValueError('not the answers whose hashes were published')
        if set(said) != set(key) or not receipt['prefill'] or receipt['level'] != '0.2' or receipt['answer_cap'] != 48 or any(r['think']['started'] for r in said.values()) or bool(receipt['adapter']) != (a == 'lora'):
            raise ValueError('another setting than the plan names')
        same.add((receipt['data'], receipt['weights'], json.dumps(receipt['modules'], sort_keys=True)))
        if receipt['data'] != made['requests.jsonl'] or a == 'near' and receipt['requests'] != made['near.jsonl'] or a == 'lora' and receipt['adapter'] != made['lora/adapter_model.safetensors'] or any(made.get(k, v) != v for k, v in receipt['modules'].items()):
            raise ValueError('other questions, another LoRA or another runner')
        right[a] = {i for i in key if cheap.picked(said[i]['answer'], options[i]) == key[i]}
        told[a] = dict(right=len(right[a]), **{l: sum(level[i] == l for i in right[a]) for l in cheap.MIX}, cut=sum(not r['ended'] for r in said.values()), steps=sum(r['steps'] for r in said.values()))
    if len(same) != 1:
        raise ValueError('the arms differ in more than their help')
    print(json.dumps(dict(verdict=verdict(told['lora']['right'], told['near']['right'], told['lora']['steps'] <= SHORT * len(key)), arms=told, only_lora=len(right['lora'] - right['stock']), only_stock=len(right['stock'] - right['lora'])), indent=1))


if __name__ == '__main__':
    assert [verdict(*x)[:6] for x in ((215,), (214,), (205,), (204,), (230, 0, False), (230, 215), (230, 214))] == ['a blin', 'one se', 'one se', 'closed', 'closed', 'closed', 'a blin']
    main(Path(sys.argv[1]))
