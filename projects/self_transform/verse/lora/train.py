"""PLAN.md: the odd-one-out trainer with poems for rows. usage and environment as there, and ODD names that train.py."""
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import sys

spec = importlib.util.spec_from_file_location('odd_train', os.environ['ODD'])
odd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(odd)
MOST, GOALS, LONGEST, ENOUGH = 880, 500, 400, .9  # tokens in one update, tokens to learn in one update, tokens in one row, and the share of the first loss that has to be reached after one round


def rows(tok, path):
    text, end, found = '<|content_text|>', '<|end_message|>', []
    for r in map(json.loads, path.read_text().splitlines()):
        before = '<|message_system|>' + text + 'Thinking effort level: ' + odd.LEVEL + end + '<|message_user|>' + text + r['ask'] + end + '<|message_model|>'
        ids, goal = tok.encode(before, add_special_tokens=False).ids + tok.encode(text, add_special_tokens=False).ids, tok.encode(r['answer'] + end, add_special_tokens=False).ids
        odd.check(tok.decode(goal, skip_special_tokens=False) == r['answer'] + end and len(ids) + len(goal) <= LONGEST, 'row ' + r['case'])
        found.append(dict(case=r['case'], epoch=r.get('epoch', 0), ids=ids, goal=goal, prompt=sha256(str(ids[:-1]).encode()).hexdigest()))
    return found


def batches(items, epoch):
    """As many poems as fit into MOST tokens and eight rows, in an order drawn by hash."""
    out, size, learn = [], 0, 0
    for x in sorted((x for x in items if x['epoch'] == epoch), key=lambda x: sha256(f"odd/{epoch}/{x['case']}".encode()).digest()):
        n = len(x['ids']) + len(x['goal']) - 1
        if not out or size + n > MOST or learn + len(x['goal']) > GOALS or len(out[-1]) == 8:
            out.append([])
            size = learn = 0
        out[-1].append(x)
        size += n
        learn += len(x['goal'])
    return out


def watched(validate, first_round):
    """Stops the run after one round if the poems held back show no clear gain. The process ends with it, so no weight has to be put back."""
    seen = {}

    def look(session, held, step):
        seen[step] = validate(session, held, step)
        if step >= first_round and min(v for k, v in seen.items() if k) > ENOUGH * seen[0]:
            odd.emit(event='stopped', step=step, why='no clear gain after one round')
            raise SystemExit(3)
        return seen[step]
    return look


if __name__ == '__main__':
    data = Path(sys.argv[1]).resolve()
    odd.rows, odd.batches, tok = rows, batches, odd.wgsl.attach()
    odd.wgsl.attach = lambda: tok
    odd.validate = watched(odd.validate, len(batches(rows(tok, data/'train.jsonl'), 1)))
    odd.main(data, Path(sys.argv[2]).resolve(), '--check' in sys.argv)
