"""Read PLAN.md: do three solved questions in the prompt already give stock what k512b4 gives?

usage: read.py choose OPEN_KEY.json DEV           picks the style on open questions. DEV holds dev-answers, dev-steps and dev-slice
       read.py lock STYLE FOLDER                  holds the run on the 120 to the plan without the key and prints its DIGEST
       read.py KEY.json SCREEN SCREEN_DIGEST OPEN_KEY.json DEV STYLE FOLDER DIGEST
SCREEN is ../fresh's stage 1. FOLDER is what bins.py wrote for the chosen style. DEV also holds long, long_check.py's record.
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
ADDED = {'answers': 738, 'steps': 1093, 'slice': 993}  # prompt tokens the examples add
OPEN_KEY = 'd3879956dd59c4f594c8b6c801b5ca834166bbf1b1a7ce268896558ea59feed5'
FIRST, OPEN_LOSSES = 36, 1


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def held(style, folder, dev=False):
    """One run's receipt and replies, once they are shown to be the plan's: stock's weights, these prompts, the same room for a thought."""
    folder, count = Path(folder)/STOCK, FIRST if dev else fresh.COUNT
    receipt = json.loads((folder/'receipt.json').read_text())
    fresh.held(receipt, [STOCK], arm=STOCK, adapter_in=None, weights_moved=None, worker=PINS['bins.py'], window=1152 + ADDED[style], count=count,
               data=PINS[('dev-' if dev else '') + style + '.jsonl'], orders=[[STOCK]] * -(-count // 12))
    if receipt['parity'] != fresh.LOCKED['parity']:
        raise ValueError(style + ' did not run on stock')
    if digest(folder/'answers.jsonl') != receipt['answers']:
        raise ValueError('lock mismatch ' + style)
    said = state.rows(folder/'answers.jsonl')
    if len(said) != count:
        raise ValueError('answers are missing ' + style)
    return receipt, said


def long(path):
    """The cached reader must match the plain one on these prompts, or no arm with examples counts."""
    found = json.loads(Path(path).read_text())
    want = dict(data=[PINS['dev-steps.jsonl'], PINS['dev-answers.jsonl']], worker=PINS['long_check.py'], decoder=PINS['generate.py'], long=PINS['long.py'],
                model=fresh.ENGINE['model'], positions=41, same_tokens=True, holds=True)
    if any(found[k] != v for k, v in want.items()) or not found['gap'] < 1e-2:
        raise ValueError('the check of long prompts does not hold')
    return found['gap']


def choose(open_key, dev):
    """The style with the fewest steps among those at most 1 net loss behind stock. If none is, the one with the most right."""
    dev = Path(dev)
    if digest(open_key) != OPEN_KEY:
        raise ValueError('not the key of the open questions')
    gap, key = long(dev/'long'), json.loads(Path(open_key).read_text())
    path = HERE.parent/'evidence'/'stage2'/STOCK/'answers.jsonl'
    if digest(path) != fresh.pins(HERE.parent/'OUTPUTS.sha256')[f'evidence/stage2/{STOCK}/answers.jsonl']:
        raise ValueError('lock mismatch stock')
    stock, table = state.rows(path), {}
    for style in ADDED:
        _, said = held(style, dev/('dev-' + style), dev=True)
        if set(said) != set(list(stock)[:FIRST]):
            raise ValueError('questions differ ' + style)
        right = sum(state.right(key[i], r) for i, r in said.items())
        table[style] = dict(right=right, steps=sum(r['steps'] for r in said.values()), opened=sum(r['think']['started'] for r in said.values()),
                            cut=sum(r['think']['started'] and not r['think']['closed'] for r in said.values()))
    base = dict(right=sum(state.right(key[i], stock[i]) for i in said), steps=sum(stock[i]['steps'] for i in said))
    close = [s for s, t in table.items() if base['right'] - t['right'] <= OPEN_LOSSES]
    chosen = min(close, key=lambda s: table[s]['steps']) if close else min(table, key=lambda s: (-table[s]['right'], table[s]['steps']))
    return dict(chosen=chosen, stock=base, styles=table, long_gap=gap)


def lock(style, folder):
    held(style, folder)
    return digest(Path(folder)/STOCK/'receipt.json')


def read(key_path, screen, screen_digest, open_key, dev, style, folder, published, draw=fresh.HERE/'draw.json'):
    choice = choose(open_key, dev)
    if style != choice['chosen']:
        raise ValueError('the style chosen on open questions is ' + choice['chosen'])
    if lock(style, folder) != published:
        raise ValueError('the run is not what was published')
    stage1, key, said, _ = fresh.screen(Path(key_path), Path(screen), screen_digest, Path(draw))
    if stage1['next_action'] != 'qualify':
        raise ValueError('the file did not qualify, so there is nothing to compare')
    receipt, replies = held(style, folder)
    _, right, totals = state.arm(key, Path(folder)/STOCK)
    good = {i for i in key if state.right(key[i], said[STOCK][i])}
    against, back, file = fresh.gap(key, said[FILE], replies), fresh.gap(key, replies, said[FILE]), fresh.versus(key, said[FILE], replies)
    close = len(good) - len(right) <= fresh.MAX_LOSSES
    verdict = even.verdict(close, against, back, file['lost'] - file['gained'])
    batches = [json.loads(x) for x in (Path(folder)/STOCK/'batches.jsonl').read_text().splitlines()]
    return dict(choice=choice, style=style, examples=totals, by_depth=fresh.depths(key, replies), against_stock=dict(gained=len(right - good), lost=len(good - right)),
                close=close, gap_to_stock=fresh.gap(key, replies, said[STOCK]), gap_to_teacher=fresh.gap(key, replies, said[STATE]),
                file=stage1['totals'][FILE], file_against_it=file, file_gap=against, prompt_tokens=sum(r['prompt_tokens'] for r in replies.values()),
                prefill_s=round(sum(b['prefill_ns'] for b in batches) / 1e9, 1), decode_s=round(sum(b['decode_ns'] for b in batches) / 1e9, 1),
                verdict=verdict, examples_already_give_the_skill=verdict != 'beats')


if __name__ == '__main__':
    if sys.argv[1] == 'choose':
        print(json.dumps(choose(*sys.argv[2:]), indent=1))
    elif sys.argv[1] == 'lock':
        print(lock(*sys.argv[2:]))
    else:
        print(json.dumps(read(*sys.argv[1:]), indent=1))
