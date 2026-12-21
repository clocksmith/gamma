"""Read state/PLAN.md's two stages with their fixed readings and the author's own scorer.

usage: read.py KEY.json STAGE1_FOLDER [STAGE2_FOLDER NEAR_ANSWERS.jsonl NEAR_KEY.json STOCK_NEAR_ANSWERS.jsonl]
A folder holds bins.py's arm folders. A reply is right by halo_state/readout.py's is_right: the number alone, ended normally.
"""
import importlib.util
import json
from pathlib import Path
import random
import sys

from halo_state.readout import is_right

HERE = Path(__file__).resolve().parent
RIVALS = ('stock-brief', 'stock-0.05')
# The author's script counts generated tokens from the model's turn marker through the end-of-sampling token. bins.py opens that
# marker in the prompt, takes the first token from the prompt's pass and stops at the end of the message, so a turn that ends
# normally counts 3 fewer decode steps than the author's tokens: 765 steps are the author's 768. Not read as the author's budget.
SPANS = (765, 766, 768)


def rows(path):
    """Replies by id. A repeated id is an error, not a silent overwrite."""
    lines = [json.loads(x) for x in Path(path).read_text().splitlines()]
    found = {r['id']: r for r in lines}
    if len(found) != len(lines):
        raise ValueError('repeated ids in ' + str(path))
    return found


def right(key, reply):
    return bool(is_right(dict(expected=key['expected']), dict(response=reply['answer'], finish_reason='stop' if reply['ended'] else 'length')))


def arm(key, folder):
    said = rows(folder/'answers.jsonl')
    if set(said) != set(key):
        raise ValueError('questions differ ' + str(folder))
    receipt = json.loads((folder/'receipt.json').read_text())
    good = {i for i in key if right(key[i], said[i])}
    depths = sorted({k['depth'] for k in key.values()})
    return said, good, dict(
        right=len(good), right_within_steps={n: sum(said[i]['steps'] <= n for i in good) for n in SPANS},
        right_after_cut=sum(said[i]['think']['started'] and not said[i]['think']['closed'] for i in good), steps=sum(r['steps'] for r in said.values()),
        thought_tokens=sum(r['think']['tokens'] for r in said.values()), opened=sum(r['think']['started'] for r in said.values()),
        cut=sum(r['think']['started'] and not r['think']['closed'] for r in said.values()), ended=sum(r['ended'] for r in said.values()),
        by_depth={d: sum(i in good for i in key if key[i]['depth'] == d) for d in depths},
        serve_ns=receipt['serve_ns'], serve_s=round(receipt['serve_ns'] / 1e9, 1), switch_s=round(receipt['switch_ns'] / 1e9, 2))


def interval(key, a, b, draws=10_000):
    """The middle 95% of the mean step gap a - b per question, over resamples of whole sets."""
    sets = {}
    for i, k in key.items():
        sets.setdefault(k['set'], []).append(i)
    groups = list(sets.values())
    rng = random.Random(0)
    means = []
    for _ in range(draws):
        picked = [i for _ in groups for i in rng.choice(groups)]
        means.append(sum(a[i]['steps'] - b[i]['steps'] for i in picked) / len(picked))
    means.sort()
    return means[int(0.025 * draws)], means[int(0.975 * draws) - 1]


def stage1(key, folder):
    out = {a: arm(key, Path(folder)/a)[2] for a in ('stock-0', 'stock-0.1', 'stock-0.2')}
    out['stage2_runs'] = out['stock-0.1']['right'] - out['stock-0']['right'] >= 12
    return out


def near_grade():
    spec = importlib.util.spec_from_file_location('near_grade', HERE.parent/'char'/'grade.py')
    found = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(found)
    return found.grade


def stage2(key, first, second, near, near_key, stock_near):
    if not stage1(key, first)['stage2_runs']:
        raise ValueError('stage 1 did not earn stage 2')
    before = rows(Path(first)/'stock-0.1'/'answers.jsonl')
    got = {a: arm(key, Path(second)/a) for a in ('stock-0.1', 'state-0.1', *RIVALS)}
    out = {a: t for a, (_, _, t) in got.items()}
    out['stock-0.2, stage 1'] = arm(key, Path(first)/'stock-0.2')[2]
    same = ('answer', 'ended', 'steps', 'think')
    out['replay'] = sum(all(got['stock-0.1'][0][i][f] == before[i][f] for f in same) for i in key)
    base_said, base_good, _ = got['stock-0.1']

    def close(a):
        good = got[a][1]
        return dict(gained=len(good - base_good), lost=len(base_good - good), close=len(base_good - good) - len(good - base_good) <= 3)

    def fewer(a, b):
        low, high = interval(key, got[a][0], got[b][0])
        return dict(steps=out[a]['steps'] - out[b]['steps'], interval=[low, high], fewer=out[a]['steps'] < out[b]['steps'] and high < 0)

    grade = near_grade()
    nk = json.loads(Path(near_key).read_text())
    near_rows = [json.loads(x) for x in Path(near).read_text().splitlines()]
    hit, table = grade(nk, near_rows)
    stock_hit, _ = grade(nk, [json.loads(x) for x in Path(stock_near).read_text().splitlines()])
    out['near'] = dict(right=table['right'], gained=len(hit - stock_hit), lost=len(stock_hit - hit), steps=table['steps'],
                       opened=sum(r['think']['started'] for r in near_rows))
    out['close'] = {a: close(a) for a in ('state-0.1', *RIVALS)}
    out['fewer'] = {b: fewer('state-0.1', b) for b in ('stock-0.1', *RIVALS)}
    rivals = [r for r in RIVALS if out['close'][r]['close']]
    n = out['near']
    out['checks'] = dict(
        close=out['close']['state-0.1']['close'], fewer_steps=out['fewer']['stock-0.1']['fewer'],
        fewer_seconds=out['state-0.1']['serve_ns'] < out['stock-0.1']['serve_ns'], beats_rivals=all(out['fewer'][r]['fewer'] for r in rivals),
        nearby=n['lost'] - n['gained'] <= 3 and n['opened'] >= 57)
    out['rivals_that_are_close'] = rivals
    out['qualifies'] = all(out['checks'].values()) if out['replay'] == len(key) else None
    return out


if __name__ == '__main__':
    key = json.loads(Path(sys.argv[1]).read_text())
    result = dict(stage1=stage1(key, sys.argv[2]))
    if len(sys.argv) > 3:
        result['stage2'] = stage2(key, sys.argv[2], *sys.argv[3:7])
    print(json.dumps(result, indent=1))
