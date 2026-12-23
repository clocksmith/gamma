"""Read PLAN.md: do solved questions in the prompt already give stock what k512b4 gives?

usage: read.py choose OPEN_KEY.json RUNS          picks the styles on open questions and prints DEV_DIGEST with them
       read.py lock OPEN_KEY.json RUNS            holds the runs on the 120 to the plan, without their key, and prints DIGEST
       read.py KEY.json SCREEN SCREEN_DIGEST OPEN_KEY.json RUNS DEV_DIGEST DIGEST
RUNS holds what examples.sh wrote: examples-long, examples-dev-STYLE for every style and examples-STYLE for each chosen one. DEV_DIGEST
is published before the runs on the 120 are locked, and DIGEST before they are read. SCREEN is ../fresh's stage 1.
"""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('even_read', HERE.parent/'even'/'read.py')
even = importlib.util.module_from_spec(spec)
spec.loader.exec_module(even)
fresh, state, STOCK, STATE, FILE = even.fresh, even.state, even.STOCK, even.fresh.STATE, even.FILE
PINS = fresh.pins(HERE/'EXAMPLES.sha256')
ADDED = {'answers': 738, 'steps': 1093, 'slice': 993, 'one': 383, 'taught': 1412}  # prompt tokens the examples add
OPEN_KEY = 'd3879956dd59c4f594c8b6c801b5ca834166bbf1b1a7ce268896558ea59feed5'
FIRST, OPEN_LOSSES, SLACK = 36, 2, 1.1


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def bound(paths):
    return sha256(''.join(digest(p) for p in paths).encode()).hexdigest()


def files(runs, name):
    return [Path(runs)/f'examples-{name}'/STOCK/n for n in ('receipt.json', 'batches.jsonl')]


def held(style, runs, dev=False):
    """One run's receipt, replies and batches, once they are shown to be the plan's: stock's weights, these prompts, the same room for a
    thought."""
    name, count = ('dev-' if dev else '') + style, FIRST if dev else fresh.COUNT
    folder = Path(runs)/f'examples-{name}'/STOCK
    receipt = json.loads((folder/'receipt.json').read_text())
    fresh.held(receipt, [STOCK], arm=STOCK, adapter_in=None, weights_moved=None, worker=PINS['bins.py'], window=1152 + ADDED[style], count=count,
               data=PINS[name + '.jsonl'], orders=[[STOCK]] * (count // 12))
    even.measured(receipt, moved=False)
    if receipt['parity'] != fresh.LOCKED['parity']:
        raise ValueError(name + ' did not run on stock')
    if digest(folder/'answers.jsonl') != receipt['answers']:
        raise ValueError('lock mismatch ' + name)
    said = state.rows(folder/'answers.jsonl')
    batches = [json.loads(x) for x in (folder/'batches.jsonl').read_text().splitlines()]
    if len(said) != count or [b['requests'] for b in batches] != [12] * (count // 12) or sum(b['steps'] for b in batches) != sum(r['steps'] for r in said.values()):
        raise ValueError('answers are missing or do not add up ' + name)
    return receipt, said, batches


def same_questions(style, said, stock):
    """Each prompt must be stock's own prompt for that question and the examples, by its length."""
    if any(i not in stock or r['prompt_tokens'] - stock[i]['prompt_tokens'] != ADDED[style] for i, r in said.items()):
        raise ValueError(style + ' was not asked these questions with its examples')


def long(path):
    """The cached reader must match the plain one on these prompts, or no arm with examples counts."""
    found = json.loads(Path(path).read_text())
    want = dict(data=[PINS['dev-taught.jsonl'], PINS['dev-steps.jsonl']], worker=PINS['long_check.py'], decoder=PINS['generate.py'], long=PINS['long.py'],
                model=fresh.ENGINE['model'], positions=41)
    if (any(found[k] != v for k, v in want.items()) or found['same_tokens'] is not True or found['holds'] is not True
            or type(found['gap']) is not float or not 0 <= found['gap'] < 1e-2 or len(found['prompt_tokens']) != 2 or min(found['prompt_tokens']) <= 1024 + 40):
        raise ValueError('the check of long prompts does not hold')
    return found['gap']


def locked(folder, name):
    if digest(folder/name) != fresh.pins(folder/'OUTPUTS.sha256')[name]:
        raise ValueError('lock mismatch ' + name)
    return state.rows(folder/name)


def pick(table, stock_right, file_steps):
    """Every style at most 2 net losses behind stock that took at most a tenth more steps than the file. If there is none, the one nearest."""
    close = [s for s, t in table.items() if stock_right - t['right'] <= OPEN_LOSSES]
    chosen = [s for s in close if table[s]['steps'] <= SLACK * file_steps]
    if not chosen:
        chosen = [min(close, key=lambda s: (table[s]['steps'], -table[s]['right'])) if close else min(table, key=lambda s: (-table[s]['right'], table[s]['steps']))]
    return sorted(chosen, key=lambda s: (table[s]['steps'], s))


def choose(open_key, runs):
    if digest(open_key) != OPEN_KEY:
        raise ValueError('not the key of the open questions')
    gap, key = long(Path(runs)/'examples-long'), json.loads(Path(open_key).read_text())
    stock = locked(HERE.parent, f'evidence/stage2/{STOCK}/answers.jsonl')
    file = locked(HERE.parent/'write', 'evidence/write1/k512b4/answers.jsonl')
    ids, table, prompts = list(stock)[:FIRST], {}, {fresh.LOCKED['prompts']}
    for style in ADDED:
        receipt, said, _ = held(style, runs, dev=True)
        same_questions(style, said, {i: stock[i] for i in ids})
        prompts.add(receipt['prompts'])
        table[style] = dict(right=sum(state.right(key[i], r) for i, r in said.items()), steps=sum(r['steps'] for r in said.values()),
                            opened=sum(r['think']['started'] for r in said.values()), cut=sum(r['think']['started'] and not r['think']['closed'] for r in said.values()))
    if len(prompts) < 1 + len(ADDED):
        raise ValueError('two styles were asked the same prompts')
    base = {a: dict(right=sum(state.right(key[i], x[i]) for i in ids), steps=sum(x[i]['steps'] for i in ids)) for a, x in (('stock', stock), ('file', file))}
    return dict(chosen=pick(table, base['stock']['right'], base['file']['steps']), styles=table, **base, long_gap=gap,
                dev_digest=bound([Path(runs)/'examples-long', *(p for s in ADDED for p in files(runs, 'dev-' + s))]))


def lock(styles, runs):
    for s in styles:
        held(s, runs)
    return bound(p for s in styles for p in files(runs, s))


def read(key_path, screen, screen_digest, open_key, runs, dev_digest, published, draw=fresh.HERE/'draw.json'):
    choice = choose(open_key, runs)
    if choice['dev_digest'] != dev_digest:
        raise ValueError('the open runs are not what was published')
    if lock(choice['chosen'], runs) != published:
        raise ValueError('the runs are not what was published')
    stage1, key, said, receipts = fresh.screen(Path(key_path), Path(screen), screen_digest, Path(draw))
    if stage1['next_action'] != 'qualify':
        raise ValueError('the file did not qualify, so there is nothing to compare')
    good, out, prompts = {i for i in key if state.right(key[i], said[STOCK][i])}, {}, {receipts[STOCK]['prompts']}
    for style in choice['chosen']:
        receipt, replies, batches = held(style, runs)
        same_questions(style, replies, said[STOCK])
        if receipt['prompts'] in prompts:
            raise ValueError(style + ' was asked the same prompts as another arm')
        prompts.add(receipt['prompts'])
        _, right, totals = state.arm(key, files(runs, style)[0].parent)
        against, back, file = fresh.gap(key, said[FILE], replies), fresh.gap(key, replies, said[FILE]), fresh.versus(key, said[FILE], replies)
        close = len(good) - len(right) <= fresh.MAX_LOSSES
        out[style] = dict(totals=totals, by_depth=fresh.depths(key, replies), against_stock=dict(gained=len(right - good), lost=len(good - right)), close=close,
                          gap_to_stock=fresh.gap(key, replies, said[STOCK]), gap_to_teacher=fresh.gap(key, replies, said[STATE]), file_against_it=file,
                          file_gap=against, prompt_tokens=sum(r['prompt_tokens'] for r in replies.values()),
                          prefill_s=round(sum(b['prefill_ns'] for b in batches) / 1e9, 1), decode_s=round(sum(b['decode_ns'] for b in batches) / 1e9, 1),
                          verdict=even.verdict(close, against, back, file['lost'] - file['gained']))
    return dict(choice=choice, file=stage1['totals'][FILE], styles=out, examples_already_give_the_skill=any(r['verdict'] != 'beats' for r in out.values()))


if __name__ == '__main__':
    if sys.argv[1] == 'choose':
        print(json.dumps(choose(*sys.argv[2:]), indent=1))
    elif sys.argv[1] == 'lock':
        print(lock(choose(*sys.argv[2:])['chosen'], sys.argv[3]))
    else:
        print(json.dumps(read(*sys.argv[1:]), indent=1))
