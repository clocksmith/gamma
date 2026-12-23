"""Read PLAN.md: does k512b4 beat #3 cut the ordinary way at its size, on the same 120 questions?

usage: read.py KEY.json SCREEN SCREEN_DIGEST r2b4 FOLDER DIGEST [r1b8 FOLDER DIGEST r4b2 FOLDER DIGEST r8b1 FOLDER DIGEST]
       read.py lock NAME FOLDER   holds a run to the plan without the key and prints its DIGEST, which is published before it is read
SCREEN is ../fresh's stage 1, read by ../fresh/read.py, unchanged. FOLDER is what bins.py wrote for one file.
"""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('fresh_read', HERE.parent/'fresh'/'read.py')
fresh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fresh)
state, FILE, STOCK = fresh.state, fresh.FILE, fresh.STOCK
PINS = fresh.pins(HERE/'EVEN.sha256')
ORDER = ('r2b4', 'r1b8', 'r4b2', 'r8b1')


def held(name, folder):
    """The run's receipt, once it is shown to be the plan's: bins.py, this file written in, these questions, every answer present."""
    folder = Path(folder)/FILE
    receipt = json.loads((folder/'receipt.json').read_text())
    fresh.held(receipt, [FILE], arm=FILE, adapter=PINS[name + '.stlr'], adapter_in='file', worker=PINS['bins.py'], data=PINS['requests.jsonl'])
    if not receipt['weights_moved'] or receipt['weights_moved']['moved'] < 1:
        raise ValueError(name + ' moved nothing')
    if sha256((folder/'answers.jsonl').read_bytes()).hexdigest() != receipt['answers']:
        raise ValueError('lock mismatch ' + name)
    if len(state.rows(folder/'answers.jsonl')) != fresh.COUNT:
        raise ValueError('answers are missing ' + name)
    return receipt


def lock(name, folder):
    held(name, folder)
    return sha256((Path(folder)/FILE/'receipt.json').read_bytes()).hexdigest()


def verdict(close, gap, back, behind):
    """The file against one rival. A rival more than 3 net losses behind stock has lost the skill, however few steps it takes."""
    if not close or gap['fewer'] and behind <= fresh.MAX_LOSSES:
        return 'beats'
    return 'loses to' if back['fewer'] else 'ties with'


def read(key_path, screen, digest, runs, draw=fresh.HERE/'draw.json'):
    names = [n for n, _, _ in runs]
    if names != list(ORDER) and names != ['r2b4']:
        raise ValueError('r2b4 is read first and alone, or with all the others')
    for name, folder, published in runs:
        if lock(name, folder) != published:
            raise ValueError(name + ' is not what was published')
    stage1, key, said, receipts = fresh.screen(Path(key_path), Path(screen), digest, Path(draw))
    if stage1['next_action'] != 'qualify':
        raise ValueError('the file did not qualify, so there is nothing to compare')
    good = {i for i in key if state.right(key[i], said[STOCK][i])}
    records = {json.dumps(receipts[a]['parity'], sort_keys=True) for a in (STOCK, FILE)}
    out = {}
    for name, folder, _ in runs:
        receipt = held(name, folder)
        if receipt['prompts'] != receipts[STOCK]['prompts']:
            raise ValueError(name + ' was not asked the same prompts')
        record = json.dumps(receipt['parity'], sort_keys=True)
        if record in records:  # the same weights always give the same record, so this shows that this file and no other was in
            raise ValueError(name + ' ran on the weights of another arm')
        records.add(record)
        replies, right, totals = state.arm(key, Path(folder)/FILE)
        against, back = fresh.gap(key, said[FILE], replies), fresh.gap(key, replies, said[FILE])
        file = fresh.versus(key, said[FILE], replies)
        close = len(good) - len(right) <= fresh.MAX_LOSSES
        out[name] = dict(totals=totals, by_depth=fresh.depths(key, replies), against_stock=dict(gained=len(right - good), lost=len(good - right)), close=close,
                         file_against_it=file, file_gap=against, moved=receipt['weights_moved'], verdict=verdict(close, against, back, file['lost'] - file['gained']))
    beaten = [r['verdict'] == 'beats' for r in out.values()]
    return dict(file=stage1['totals'][FILE], share_of_saving=stage1['file']['share_of_saving'], rivals=out,
                beats_every_even_cut=False if not all(beaten) else True if len(out) == len(ORDER) else None)


if __name__ == '__main__':
    if sys.argv[1] == 'lock':
        print(lock(*sys.argv[2:]))
    else:
        rest = sys.argv[4:]
        print(json.dumps(read(*sys.argv[1:4], [tuple(rest[n:n + 3]) for n in range(0, len(rest), 3)]), indent=1))
