"""Read both stages of PLAN.md. Stage 1 is read by read_screen.py, unchanged; this adds the rivals and the nearby questions.

usage: read.py KEY.json SCREEN SCREEN_DIGEST [RIVALS NEAR_KEY.json STOCK_NEAR FILE_NEAR]
SCREEN, RIVALS and FILE_NEAR are the folders screen_bins.py, bins.py and near_file.py wrote. draw.json beside this file names the draw.
"""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FILE_SHA = 'a59dee0aaca2ba479639f78d3a05bbcf67403a13090150db99c78db6bc360d9c'
TEACHER_SHA = '452cac0555a3068da613622e67712ccbf0c80a3633e14779148014e9d95677ee'
RIVALS = {'stock-brief': ('0.1', '\nThink in under 30 words.'), 'stock-0.05': ('0.05', '')}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    found = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(found)
    return found


sys.path.insert(0, str(ROOT))
import read_screen  # noqa: E402

state, STOCK, STATE, FILE = read_screen.state, read_screen.STOCK, read_screen.STATE, read_screen.FILE
swift = load('swift_fresh_read', ROOT/'swift'/'fresh'/'read.py')


def gap(key, a, b):
    low, high = state.interval(key, a, b)
    steps = sum(r['steps'] for r in a.values()) - sum(r['steps'] for r in b.values())
    return dict(steps=steps, interval=[low, high], fewer=steps < 0 and high < 0)


def screen(key_path, folder, digest, draw):
    out = read_screen.read(folder, digest, key_path, draw)
    if set(out['totals']) != {STOCK, STATE, FILE}:
        raise ValueError('stage 1 must hold stock, #3 and the file')
    receipts = {a: json.loads((folder/a/'receipt.json').read_text()) for a in out['totals']}
    if (receipts[FILE]['adapter'], receipts[STATE]['adapter'], receipts[STOCK]['adapter']) != (FILE_SHA, TEACHER_SHA, None):
        raise ValueError('stage 1 ran other weights')
    key = json.loads(key_path.read_text())
    said = {a: state.rows(folder/a/'answers.jsonl') for a in receipts}
    stock, teacher, file = (out['totals'][a] for a in (STOCK, STATE, FILE))
    saved, switch = stock['serve_ns'] - file['serve_ns'], receipts[FILE]['switch_ns']
    batches = len(receipts[FILE]['orders'])
    each = (saved + switch) / len(key)  # what one question saves before any switching is counted
    out['file'] = dict(gap_to_teacher=gap(key, said[FILE], said[STATE]), share_of_saving=(stock['steps'] - file['steps']) / (stock['steps'] - teacher['steps'])
                       if stock['steps'] != teacher['steps'] else None, moved=receipts[FILE]['weights_moved'], switch_s=round(switch / 1e9, 1),
                       repays_after_questions=round(switch / batches / each, 1) if each > 0 else None)
    return out, key, said, receipts


def rivals(key, said, receipts, folder):
    good = {i for i in key if state.right(key[i], said[STOCK][i])}
    out = {}
    for name, (level, added) in RIVALS.items():
        receipt = json.loads((folder/name/'receipt.json').read_text())
        same = ('data', 'model', 'tokenizer', 'decoder', 'weights', 'window', 'answer_cap', 'lanes', 'threads', 'count')
        if (receipt['adapter'] is not None or (receipt['level'], receipt['added']) != (level, added)
                or any(receipt[k] != receipts[STOCK][k] for k in same)
                or sha256((folder/name/'answers.jsonl').read_bytes()).hexdigest() != receipt['answers']):
            raise ValueError('invalid rival ' + name)
        replies, right, totals = state.arm(key, folder/name)
        out[name] = dict(totals=totals, gained=len(right - good), lost=len(good - right), close=len(good) - len(right) <= 3,
                         file_gap=gap(key, said[FILE], replies))
    return out


def nearby(near_key, stock_near, file_near):
    swift.FILE = FILE_SHA  # the same check as for Swift's file, for this one
    return swift.nearby(near_key, stock_near, file_near)


def read(key_path, folder, digest, rest=(), draw=HERE/'draw.json'):
    out, key, said, receipts = screen(Path(key_path), Path(folder), digest, Path(draw))
    result = dict(stage1=out, rivals=None, near=None, checks={'stage 1': out['next_action'] == 'qualify', 'beats rivals': None, 'nearby': None})
    if rest:
        if not result['checks']['stage 1']:
            raise ValueError('stage 1 did not earn stage 2')
        result['rivals'] = rivals(key, said, receipts, Path(rest[0]))
        result['checks']['beats rivals'] = all(r['file_gap']['fewer'] for r in result['rivals'].values() if r['close'])
        result['near'] = nearby(*rest[1:])
        if not result['near']['counts']:
            raise ValueError('the nearby run does not count')
        result['checks']['nearby'] = result['near']['holds']
    parts = result['checks'].values()
    result['g4'] = False if False in parts else None if None in parts else True
    return result


if __name__ == '__main__':
    print(json.dumps(read(*sys.argv[1:4], sys.argv[4:]), indent=1))
