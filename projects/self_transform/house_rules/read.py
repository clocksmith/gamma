"""Marks one step's answers and applies PLAN.md's first rule. usage: read.py AUTHOR KEY.json RUN HASHES

AUTHOR holds desk.py. RUN is quick.py's folder, named step-1/once and so on. HASHES is ANSWERS.sha256, published before.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
AT_ONCE, ENOUGH, SIZES = ('rules', 'short', 'rules_shown', 'short_shown'), 30, {'step-1': 32, 'step-2': 32, 'step-3': 64}
sha = lambda path: sha256(Path(path).read_bytes()).hexdigest()
hashes = lambda path: dict(reversed(x.split()) for x in Path(path).read_text().splitlines())


def need(ok, why):
    if not ok:
        raise SystemExit(why)


def facts(reply):
    """The one JSON object in a reply with the nine facts, or None."""
    try:
        found = json.loads(reply[reply.index('{'):reply.rindex('}') + 1])
    except ValueError:
        return None
    return found if type(found) is dict and set(found) == {'days', 'channel', 'receipt', 'member', 'handoff', 'used', 'box', 'kind', 'price'} else None


def marked(desk, arm, reply):
    """What the reply decides. From `facts` the author's judge decides."""
    if arm != 'facts':
        return desk.read(reply)
    found = facts(reply)
    try:
        return found and desk.decide(found)
    except (TypeError, ValueError):
        return None


def main(author, key, run, published):
    sys.path.insert(0, str(author))
    import desk
    made, pinned, step, table, first = hashes(HERE/'MADE.sha256'), hashes(published), run.parent.name, {}, None
    need(sha(key) == made['key.json'] and sha(author/'desk.py') == made['author/desk.py'], 'another key or judge')
    key, start = json.loads(key.read_text()), sum(n for s, n in SIZES.items() if s < step)
    ids = [f'desk-{i:03}' for i in range(start, start + SIZES[step])]
    arms = json.loads((run.parent/'arms.json').read_text())
    need(sha(run.parent/'arms.json') == made[f'{step}/arms.json'], 'other arms')
    for a in sorted(x.name for x in run.iterdir() if x.is_dir()):
        receipt, rows = json.loads((run/a/'receipt.json').read_text()), [json.loads(x) for x in (run/a/'answers.jsonl').read_text().splitlines()]
        first = first or receipt
        need(all(receipt[k] == first[k] for k in ('model', 'weights', 'modules', 'tokenizer')), 'another model or runner')
        need(pinned[f'{step}/{run.name}/{a}'] == sha(run/a/'answers.jsonl') == receipt['answers'], f'{a}: not the answers whose hash was published')
        need([r['id'] for r in rows] == ids or sorted(r['id'] for r in rows) == ids, f'{a}: other messages')
        if a == 'lora' and receipt['adapter'].startswith('abc595b3'):
            continue  # the SQL LoRA, which the runner insists on
        asked = arms.get(a, dict(requests='requests.jsonl', level='none', prefill=True))
        need(receipt['requests'] == made[f"{step}/{asked['requests']}"] and receipt['level'] == dict(none='0', low='0.2', high='0.9')[asked['level']] and receipt['prefill'] == asked['prefill'] and bool(receipt['adapter']) == (a == 'lora'), f'{a}: not asked as planned')
        need(asked['level'] != 'none' or not any(r['think']['started'] for r in rows), f'{a}: an answer at once began with a thought')
        said = {r['id']: marked(desk, a, r['answer']) for r in rows}
        table[a] = dict(right=sum(said[i] == key[i] for i in ids), nothing=sum(x is None for x in said.values()), **{f'{f}_wrong': sum(bool(x) and x[f] != key[i][f] for i, x in said.items()) for f in ('action', 'fee', 'sign')},
                        cut=sum(not r['ended'] for r in rows), written=sum(r['steps'] for r in rows), read=sum(r['prompt_tokens'] for r in rows))
    if run.name == 'once':
        need({*AT_ONCE, 'facts'} <= set(table), 'an arm is missing')
        best = max(table[a]['right'] for a in AT_ONCE)
        table['said'] = 'closed: a prompt does it at once' if step == 'step-1' and best >= ENOUGH else 'go on'
    print(json.dumps(table, indent=1))


if __name__ == '__main__':
    main(*(Path(x).resolve() for x in sys.argv[1:]))
