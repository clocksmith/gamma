"""PLAN.md's rule. usage: CMU=... read.py RUN RETRY      quick.py's folder and retry.py's. ASK.sha256 names what was asked and ANSWERS.sha256 the answers, both pushed first."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE, ARMS = Path(__file__).resolve().parent, ('stock', 'few', 'lora')
lines = lambda path: [json.loads(x) for x in Path(path).read_text().splitlines()]
sha = lambda path: sha256(Path(path).read_bytes()).hexdigest()
pins = lambda name: dict(reversed(x.split()) for x in (HERE/name).read_text().splitlines())


def verdict(right, retry, tokens):
    if right <= 7:
        return 'closed'
    if tokens > 150:
        return 'closed: a thought could hide in what it writes'
    if retry >= right:
        return 'closed: trying again does it without a LoRA'
    return 'a blind test on new requests' if right >= 14 else 'one second LoRA with twice the poems'


def main(run, again):
    made, pinned, told, same = pins('ASK.sha256'), pins('ANSWERS.sha256'), {}, set()
    folders = {a: run/a for a in ARMS} | {'retry': again}
    for a, folder in folders.items():
        path, receipt = folder/'answers.jsonl', json.loads((folder/'receipt.json').read_text())
        said = lines(path)
        if not pinned[f'{a}/answers.jsonl'] == receipt['answers'] == sha(path):
            raise ValueError('not the answers whose hashes were published')
        if len(said) != 24 or len({r['id'] for r in said}) != 24 or any(r['think']['started'] for r in said) or (receipt['level'], receipt['answer_cap'], receipt['data']) != ('0.2', 400, made['requests.jsonl']):
            raise ValueError('another setting than the plan names')
        if (receipt.get('adapter') or None) != (made['lora/adapter_model.safetensors'] if a == 'lora' else None) or not {'quick.py', 'generate.py', 'expert.so'} <= set(receipt['modules']) or any(made.get(k) != v for k, v in receipt['modules'].items()):
            raise ValueError('another LoRA or runner')
        if (receipt['marker'], receipt['tries']) != (made['verse.mjs'], 4) if a == 'retry' else not receipt['prefill'] or receipt['examples'] != (made['examples.jsonl'] if a == 'few' else None):
            raise ValueError('another marker, other examples or an answer that was not opened')
        same.add(receipt['weights'])
        wrong = json.loads(subprocess.run(['node', HERE.parent/'verse.mjs', '--mark', path], check=True, capture_output=True, text=True).stdout)
        told[a] = dict(right=sum(x is None for x in wrong.values()), tokens=sum(r['steps'] for r in said) / 24, wrong={i: x for i, x in wrong.items() if x})
    if len(same) != 1 or sha(HERE.parent/'verse.mjs') != made['verse.mjs']:
        raise ValueError('other weights or another marker')
    print(json.dumps(dict(verdict=verdict(told['lora']['right'], told['retry']['right'], told['lora']['tokens']), arms=told), indent=1))


if __name__ == '__main__':
    assert [verdict(*x)[:9] for x in ((14, 3, 60), (13, 3, 60), (8, 3, 60), (7, 3, 60), (20, 20, 60), (20, 3, 151), (20, 19, 150))] == ['a blind t', 'one secon', 'one secon', 'closed', 'closed: t', 'closed: a', 'a blind t']
    main(Path(sys.argv[1]), Path(sys.argv[2]))
