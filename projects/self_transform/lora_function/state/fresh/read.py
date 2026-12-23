"""Read both stages of PLAN.md. Stage 1 is read by read_screen.py, unchanged; this adds the rivals and the nearby questions.

usage: read.py KEY.json SCREEN SCREEN_DIGEST [RIVALS NEAR_KEY.json STOCK_NEAR FILE_NEAR STAGE2_DIGEST]
       read.py check SCREEN SCREEN_DIGEST   holds stage 1 to the plan without the key, and runs before the key is opened
       read.py lock RIVALS FILE_NEAR   prints STAGE2_DIGEST, which is published before stage 2 is graded
SCREEN, RIVALS and FILE_NEAR are the folders screen_bins.py, bins.py and near_file.py wrote. draw.json beside this file names the draw.

Arms that agree with each other can still all be wrong, so every receipt is also held to PLAN.md's settings, to the inputs pinned in
SCREEN.sha256 and to the engine of the locked stage 2 run. Stock's nearby answers and the nearby key must match their published hashes.
`all_six` says whether PLAN.md's six checks hold. It is not a G4 verdict: PLAN.md's Outcomes says what else that needs.
"""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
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


def pins(path):
    return {name.strip(): digest for digest, name in (line.split(maxsplit=1) for line in path.read_text().splitlines())}


PINS = pins(HERE/'SCREEN.sha256')
FILE_SHA, TEACHER_SHA = PINS['k512b4.stlr'], PINS['state/adapter_model.safetensors']
COUNT, BATCHES, MAX_LOSSES = 120, 10, 3


def published(folder, name):
    """A receipt this project has already locked."""
    return read_screen.locked(folder/name, pins(folder/'OUTPUTS.sha256')[name])


MOVED = published(ROOT/'state'/'write', 'evidence/write1/k512b4/receipt.json')['weights_moved']  # what this file moves in these weights
LOCKED = published(ROOT/'state', 'evidence/stage2/stock-0.1/receipt.json')
ENGINE = {k: LOCKED[k] for k in ('model', 'tokenizer', 'torch', 'weights')} | dict(
    decoder=PINS['generate.py'], lanes=12, threads=6, window=1152, answer_cap=64, count=COUNT)


def held(receipt, arms, **want):
    """Refuse a receipt that is not this plan's: its settings, code, weights and turns, and no difference in the three-pass check."""
    turns = [arms[n % len(arms):] + arms[:n % len(arms)] for n in range(BATCHES)]
    want = dict(level='0.1', added='', adapter=None, orders=turns, **ENGINE) | want
    differ = [k for k, v in want.items() if receipt[k] != v] + ['parity'] * (receipt['parity']['three_pass'] != 0.0)
    if differ:
        raise ValueError(f"{want['arm']} is not PLAN.md's run: {', '.join(differ)}")


def gap(key, a, b):
    low, high = state.interval(key, a, b)
    steps = sum(r['steps'] for r in a.values()) - sum(r['steps'] for r in b.values())
    return dict(steps=steps, interval=[low, high], fewer=steps < 0 and high < 0)


def versus(key, a, b):
    a, b = ({i for i in key if state.right(key[i], x[i])} for x in (a, b))
    return dict(gained=len(a - b), lost=len(b - a))


def depths(key, said):
    """Right answers, steps, and thoughts opened and cut off, by how many moves a question holds."""
    out = {}
    for i, r in said.items():
        d = out.setdefault(key[i]['depth'], dict(right=0, steps=0, opened=0, cut=0))
        for k, v in dict(right=state.right(key[i], r), steps=r['steps'], opened=r['think']['started'],
                         cut=r['think']['started'] and not r['think']['closed']).items():
            d[k] += v
    return dict(sorted(out.items()))


def lock(folder, file_near):
    """One digest over stage 2's receipts, which hold the hashes of its answers."""
    files = [Path(folder)/a/'receipt.json' for a in RIVALS]
    files += [Path(file_near)/n for n in ('checks.json', 'near-111/receipt.json', 'near-think-111/receipt.json')]
    return sha256(''.join(sha256(p.read_bytes()).hexdigest() for p in files).encode()).hexdigest()


def checked(folder, digest, draw):
    """Hold stage 1 to PLAN.md. No key is needed, so a refusal is known while the questions are still unseen."""
    sealed, receipts, _ = read_screen.sealed(folder, digest, draw)
    if set(receipts) != {STOCK, STATE, FILE} or (sealed['count'], sealed['max_losses']) != (COUNT, MAX_LOSSES):
        raise ValueError('stage 1 must ask stock, #3 and the file 120 questions with 3 losses allowed')
    for a, adapter in ((STOCK, None), (STATE, TEACHER_SHA), (FILE, FILE_SHA)):
        held(receipts[a], [STOCK, STATE, FILE], arm=a, adapter=adapter, worker=PINS['screen_bins.py'], bins=PINS['bins.py'],
             weights_moved=MOVED if a == FILE else None)
    said = {a: state.rows(folder/a/'answers.jsonl') for a in receipts}
    if any(len(x) != COUNT or set(x) != set(said[STOCK]) or sum(r['steps'] for r in x.values()) != receipts[a]['steps'] for a, x in said.items()):
        raise ValueError('answers are missing or their steps do not add up')
    return receipts, said


def screen(key_path, folder, digest, draw):
    receipts, said = checked(folder, digest, draw)
    out = read_screen.read(folder, digest, key_path, draw)
    key = json.loads(key_path.read_text())
    stock, teacher, file = (out['totals'][a] for a in (STOCK, STATE, FILE))
    saved, switch = stock['serve_ns'] - file['serve_ns'], receipts[FILE]['switch_ns']
    batches = len(receipts[FILE]['orders'])
    each = (saved + switch) / len(key)  # what one question saves before any switching is counted
    out['by_depth'] = {a: depths(key, x) for a, x in said.items()}
    out['file'] = dict(against_teacher=versus(key, said[FILE], said[STATE]), gap_to_teacher=gap(key, said[FILE], said[STATE]), share_of_saving=(stock['steps'] - file['steps']) / (stock['steps'] - teacher['steps'])
                       if stock['steps'] != teacher['steps'] else None, moved=receipts[FILE]['weights_moved'], switch_s=round(switch / 1e9, 1),
                       repays_after_questions=round(switch / batches / each, 1) if each > 0 else None)
    return out, key, said, receipts


def rivals(key, said, receipts, folder):
    good = {i for i in key if state.right(key[i], said[STOCK][i])}
    out, prompts = {}, {receipts[STOCK]['prompts']}
    for name, (level, added) in RIVALS.items():
        receipt = json.loads((folder/name/'receipt.json').read_text())
        held(receipt, list(RIVALS), arm=name, level=level, added=added, worker=PINS['bins.py'], data=receipts[STOCK]['data'])
        if sha256((folder/name/'answers.jsonl').read_bytes()).hexdigest() != receipt['answers']:
            raise ValueError('lock mismatch ' + name)
        prompts.add(receipt['prompts'])
        replies, right, totals = state.arm(key, folder/name)
        out[name] = dict(totals=totals, by_depth=depths(key, replies), gained=len(right - good), lost=len(good - right), close=len(good) - len(right) <= 3,
                         file_gap=gap(key, said[FILE], replies))
    if len(prompts) < 1 + len(RIVALS):
        raise ValueError('a rival was asked the same prompts as another arm')
    return out


def nearby(near_key, stock_near, file_near, installed):
    """Check 6. `installed` is the file's three-pass record from stage 1. The same weights give the same record in every process, and
    ask.py's receipt does not say what was moved, so this shows that the file was in."""
    names = ('checks.json', *(f'{arm}/{file}' for arm in ('near', 'near-think') for file in ('answers.jsonl', 'receipt.json')))
    hashes = {Path(stock_near)/n: pins(ROOT/'ceam'/'OUTPUTS.sha256')['stock1/' + n] for n in names}
    hashes[Path(near_key)] = pins(ROOT/'char'/'PRIVATE.sha256')['neighbors-key.json']
    for path, digest in hashes.items():
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('lock mismatch ' + str(path))
    swift.FILE = FILE_SHA  # the same check as for Swift's file, for this one
    if json.loads((Path(file_near)/'checks.json').read_text())['adapter'] != installed:
        raise ValueError('the nearby run did not hold the weights stage 1 held')
    out = swift.nearby(near_key, stock_near, file_near)
    nk, grade = json.loads(Path(near_key).read_text()), state.near_grade()
    for arm in ('near', 'near-think'):
        stock, file = (grade(nk, list(state.rows(p/'answers.jsonl').values()))[0] for p in (Path(stock_near)/arm, Path(file_near)/(arm + '-111')))
        out[arm]['by_kind'] = {k: dict(of=sum(i.startswith(k + '-') for i in nk), stock=sum(i.startswith(k + '-') for i in stock),
                                       gained=sum(i.startswith(k + '-') for i in file - stock), lost=sum(i.startswith(k + '-') for i in stock - file))
                               for k in sorted({i.split('-')[0] for i in nk})}
    return out


def read(key_path, folder, digest, rest=(), draw=HERE/'draw.json'):
    out, key, said, receipts = screen(Path(key_path), Path(folder), digest, Path(draw))
    result = dict(stage1=out, rivals=None, near=None, checks={'stage 1': out['next_action'] == 'qualify', 'beats rivals': None, 'nearby': None})
    if rest:
        if not result['checks']['stage 1']:
            raise ValueError('stage 1 did not earn stage 2')
        folder, near_key, stock_near, file_near, second = rest
        if lock(folder, file_near) != second:
            raise ValueError('stage 2 is not what was published')
        result['rivals'] = rivals(key, said, receipts, Path(folder))
        result['checks']['beats rivals'] = all(r['file_gap']['fewer'] for r in result['rivals'].values() if r['close'])
        result['close_rivals'] = [a for a, r in result['rivals'].items() if r['close']]
        result['near'] = nearby(near_key, stock_near, file_near, receipts[FILE]['parity'])
        if not result['near']['counts']:
            raise ValueError('the nearby run does not count')
        result['checks']['nearby'] = result['near']['holds']
    parts = result['checks'].values()
    result['all_six'] = False if False in parts else None if None in parts else True
    return result


if __name__ == '__main__':
    if sys.argv[1] == 'lock':
        print(lock(*sys.argv[2:]))
    elif sys.argv[1] == 'check':
        checked(Path(sys.argv[2]), sys.argv[3], HERE/'draw.json')
        print('stage 1 is the run in PLAN.md; the key was not used')
    else:
        print(json.dumps(read(*sys.argv[1:4], sys.argv[4:]), indent=1))
