"""Read swift/fresh/PLAN.md: on the author's 120 bin questions, does Swift rank 4 still save thinking, and does k256b4 replace it?

usage: read.py KEY.json STAGE1 STAGE2 [NEAR_KEY.json STOCK_NEAR FILE_NEAR]
STAGE1 and STAGE2 hold bins.py's arm folders. STOCK_NEAR is #7's stock1 run, with near/ and near-think/, and FILE_NEAR is
near_file.py's, with near-111/ and near-think-111/. Without the nearby folders, check 6 and both verdicts stay open (None) unless another part has failed.
Scoring and the step interval are #3's read.py's. #3's own adapter and checks are not read here.
"""
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent.parent
FILE = 'a6e604a508b66058c3e8401bdca3a25148769d412d17e3f7db0eaa3e5cb8a730'  # k256b4.stlr
SWIFT = '614dac4ac582a609256f3fe5300972b0de70b12bf4f277d2f60cfa13127cc845'  # Swift rank 4, adapter_model.safetensors
OPENED = 57  # thoughts opened of the 60 nearby, as #3's check 5
COUNT = 120
RIVALS = ('stock-brief', 'stock-0.05')
ARMS = ('stock-0.1', 'swift-0.1', 'file-0.1', *RIVALS)


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    found = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(found)
    return found


sys.path.insert(0, str(ROOT/'state'))
state = module('state_read', ROOT/'state'/'read.py')
near_valid = module('near_valid', ROOT/'swift'/'more'/'near_valid.py')


def bins(key, first, second):
    """T1 and T2, checks 1 to 5, the two G4 checks, and what is reported beside them."""
    if not state.stage1(key, first)['stage2_runs']:
        raise ValueError('stage 1 did not earn stage 2')
    second = Path(second)
    got = {a: state.arm(key, second/a) for a in ARMS}
    receipts = {a: json.loads((second/a/'receipt.json').read_text()) for a in ARMS}
    out = dict(arms={a: t for a, (_, _, t) in got.items()})
    before = state.rows(Path(first)/'stock-0.1'/'answers.jsonl')
    same = ('answer', 'ended', 'steps', 'think')
    out['replay'] = sum(all(got['stock-0.1'][0][i][f] == before[i][f] for f in same) for i in key)
    steps = {a: out['arms'][a]['steps'] for a in ARMS}

    def against(a, b='stock-0.1'):
        good, other = got[a][1], got[b][1]
        low, high = state.interval(key, got[a][0], got[b][0])
        return dict(gained=len(good - other), lost=len(other - good), close=len(other - good) - len(good - other) <= 3,
                    steps=steps[a] - steps[b], interval=[low, high], fewer=steps[a] < steps[b] and high < 0)

    swift, file = against('swift-0.1'), against('file-0.1')
    saving = steps['stock-0.1'] - steps['swift-0.1']
    out['swift'] = dict(**swift, useful=swift['close'] and swift['fewer'])
    file_receipt, stock_receipt = receipts['file-0.1'], receipts['stock-0.1']
    out['file'] = dict(
        against_stock=file, against_swift=against('file-0.1', 'swift-0.1'), same_choice_as_swift=sum(
            got['file-0.1'][0][i]['answer'] == got['swift-0.1'][0][i]['answer'] for i in key),
        share_of_saving=(steps['stock-0.1'] - steps['file-0.1']) / saving if saving else None,
        moved=file_receipt['weights_moved'], switch_s=file_receipt['switch_ns'] / 1e9)
    saved_ns = stock_receipt['serve_ns'] - (file_receipt['serve_ns'] - file_receipt['switch_ns'])
    batches = len(file_receipt['orders'])
    out['file']['repays_after_questions'] = (file_receipt['switch_ns'] / batches) / (saved_ns / len(key)) if saved_ns > 0 else None
    out['checks'] = dict(
        as_right=out['arms']['file-0.1']['right'] >= out['arms']['swift-0.1']['right'],
        close=file['close'],
        fewer_steps=file['fewer'],
        fewer_seconds=file_receipt['serve_ns'] < stock_receipt['serve_ns'],
        undo=len({r['weights'] for r in receipts.values()}) == 1 and file_receipt['adapter'] == FILE
        and receipts['swift-0.1']['adapter'] == SWIFT and bool(file_receipt['weights_moved'] and file_receipt['weights_moved']['moved'] > 0))
    close = {r: against(r) for r in RIVALS}
    file_fewer = {r: against('file-0.1', r) for r in RIVALS}
    out['rivals'] = dict(against_stock=close, file_fewer=file_fewer, swift_fewer={r: against('swift-0.1', r) for r in RIVALS},
                         close=[r for r in RIVALS if close[r]['close']])
    out['g4_checks'] = dict(as_right_as_stock=out['arms']['file-0.1']['right'] >= out['arms']['stock-0.1']['right'],
                            beats_rivals=all(file_fewer[r]['fewer'] for r in out['rivals']['close']))
    options = [a for a in ARMS if a == 'stock-0.1' or against(a)['close']]
    out['best_choice'] = min(options, key=lambda a: (steps[a], ARMS.index(a)))
    out['valid'] = len(key) == COUNT and out['replay'] == COUNT
    return out


def nearby(near_key, stock_near, file_near):
    """Check 6, counted only if near_valid.py passes with k256b4's hash in place of rank 4's."""
    near_valid.ADAPTER = FILE
    counts, found = near_valid.check(stock_near, file_near)
    grade = state.near_grade()
    nk = json.loads(Path(near_key).read_text())
    out = dict(counts=counts, valid=found)
    for arm in ('near', 'near-think'):
        stock_hit, stock_table = grade(nk, [json.loads(x) for x in (Path(stock_near)/arm/'answers.jsonl').read_text().splitlines()])
        rows = [json.loads(x) for x in (Path(file_near)/(arm + '-111')/'answers.jsonl').read_text().splitlines()]
        hit, table = grade(nk, rows)
        out[arm] = dict(stock=stock_table['right'], file=table['right'], gained=len(hit - stock_hit), lost=len(stock_hit - hit),
                        steps=(stock_table['steps'], table['steps']), opened=sum(r['think']['started'] for r in rows),
                        informative=stock_table['right'] >= 4)
    out['holds'] = all(out[a]['lost'] - out[a]['gained'] <= 3 for a in ('near', 'near-think')) and out['near-think']['opened'] >= OPENED
    return out


def read(key, first, second, near_key=None, stock_near=None, file_near=None):
    out = bins(key, first, second)
    if near_key:
        out['near'] = nearby(near_key, stock_near, file_near)
        out['valid'] = out['valid'] and out['near']['counts']
        out['checks']['nearby'] = out['near']['holds']
    else:
        out['checks']['nearby'] = None
    out['replaces_r4'] = verdict(out['valid'], [out['swift']['useful'], *out['checks'].values()])
    out['g4'] = verdict(out['valid'], [out['replaces_r4'], *out['g4_checks'].values()])
    return out


def verdict(valid, parts):
    """None if the run does not count or a part is still open and none has failed; otherwise whether all hold."""
    if not valid:
        return None
    if any(p is False for p in parts):
        return False
    return None if any(p is None for p in parts) else True


if __name__ == '__main__':
    key = json.loads(Path(sys.argv[1]).read_text())
    print(json.dumps(read(key, *sys.argv[2:8]), indent=1))
