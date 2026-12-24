"""Round 2's rule for row 49, and what chance does to it.

usage: rule2.py RUN MARKS.json REQUESTS.jsonl [ROUND1]   apply the rule
       rule2.py --chance                                 print the tables of ROUND2.md. No answer is read. The seed is fixed.

RUN holds a folder for each arm, as quick.py wrote it. MARKS.json is the grader's. ROUND1 is round 1's run. It is given only when `few` and
`stock` are its answers and were not run again. Then the LoRA has to have repeated round 1's answers, or nothing is read.
"""
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import random
from statistics import NormalDist, mean
import sys

COUNT, MARK = 128, '\n\nQuestion: '
LEAD, LUCK = 8, 0.05  # to go on, the LoRA needs this many more right, and a coin toss must do as well at most this often
BEHIND, ASK = 3, 5    # to be kept for its cost, it may be this many behind the best stock arm. Chance alone lifts the best of several by about 3. Up to ASK, the owner decides
CHEAP = 3             # `fast` counts as cheap, and so does any stock arm that writes at most this many times the LoRA's tokens
NEED = {'lora', 'stock', 'few', 'fast'}  # without round 1's two arms "the best stock arm" is not what the plan says. `fast` says what stock can do as cheaply


def luck(won, lost):
    """How often a coin toss for each question on which the two differ gives at least this many (McNemar's exact test, one side)."""
    return sum(comb(won + lost, k) for k in range(won, won + lost + 1)) / 2**(won + lost)


def against(lora, other):
    won, lost = sum(a and not b for a, b in zip(lora, other)), sum(b and not a for a, b in zip(lora, other))
    return dict(won=won, lost=lost, lead=won - lost, luck=luck(won, lost))


def refuse(wrong, why):
    if wrong:
        raise ValueError(why)


def verdict(marks, written):
    """`marks`: for each arm, true or false for each question in the same order. `written`: the tokens that each arm wrote, thoughts included."""
    refuse(NEED - set(marks), f'the rule needs {sorted(NEED - set(marks))}')
    stock = [a for a in marks if a != 'lora']
    gaps = {a: against(marks['lora'], marks[a]) for a in stock}
    beats = lambda a: gaps[a]['lead'] >= LEAD and gaps[a]['luck'] <= LUCK
    best = max(stock, key=lambda a: (sum(marks[a]), -written[a]))
    cheap = [a for a in stock if a == 'fast' or written[a] <= CHEAP*written['lora']]
    if all(beats(a) for a in stock):
        said = 'blind test, for its skill'
    elif gaps[best]['lead'] >= -ASK and all(beats(a) for a in cheap):
        said = 'blind test, for its cost alone' if gaps[best]['lead'] >= -BEHIND else 'the owner decides'
    else:
        said = 'drop'
    return dict(verdict=said, best=best, cheap=cheap, right={a: sum(m) for a, m in marks.items()}, written=written, against=gaps)


def by_database(lora, other, base, draws=10_000):
    """It decides nothing. The LoRA's lead on each database, and how often it is ahead if the databases themselves are drawn again."""
    leads = {}
    for a, b, d in zip(lora, other, base):
        leads[d] = leads.get(d, 0) + a - b
    leads, rng = list(leads.values()), random.Random(0)
    ahead = sum(sum(rng.choices(leads, k=len(leads))) > 0 for _ in range(draws))/draws
    return dict(leads=leads, ahead_on=sum(x > 0 for x in leads), behind_on=sum(x < 0 for x in leads), ahead_if_redrawn=ahead)


ALIKE = ('model', 'tokenizer', 'torch', 'weights', 'data', 'count', 'answer_cap', 'share', 'threads', 'lanes')  # what every arm's receipt must agree on
SAME = ('adapter', 'adapter_config', 'prompts', 'level', 'prefill', 'window')  # and what the LoRA's two receipts must, if round 1's arms are reused


HERE = Path(__file__).resolve().parent
LORA = 'abc595b3adbe5b6480825929c02d70d9cc1a790aae7e188ee8299f4ab8cacce0'  # round 1's PINS.sha256
LEVEL = dict(none='0', high='0.9')  # as quick.py writes them
# run2.sh's 3,200, what the longest addition to a prompt takes, and `best`'s room. test_build2.py counts them again from the made files
WINDOWS = dict(stock=3200, few=3782, lora=3200, told=3934, best=4641, both=3615, fast=3615)


def planned(made):
    """What each arm's receipt has to say, from the made files: level, requests, window, whether the answer was opened, whether it saw the examples."""
    pins = {name: digest for digest, name in (x.split() for x in (made/'MADE.sha256').read_text().splitlines())}
    raw = (made/'arms2.json').read_bytes()
    refuse(pins['arms2.json'] != sha256(raw).hexdigest(), 'arms2.json is not the one in MADE.sha256')
    plain = lambda examples: dict(level='0', requests=None, prefill=False, examples=examples)
    arms = dict(lora=plain(False), stock=plain(False), few=plain(True))
    for name, x in json.loads(raw).items():
        arms[name] = dict(level=LEVEL[x['level']], requests=pins[x['requests']], prefill=x['prefill'], examples=x['examples'])
    return {a: dict(x, window=WINDOWS[a]) for a, x in arms.items()}


def load(folder, arm):
    raw, receipt = (folder/arm/'answers.jsonl').read_bytes(), json.loads((folder/arm/'receipt.json').read_text())
    refuse(receipt['arm'] != arm or receipt['answers'] != sha256(raw).hexdigest(), 'the answers are not the ones this run recorded: ' + arm)
    rows = [json.loads(x) for x in raw.splitlines()]
    refuse(len({r['id'] for r in rows}) != len(rows), 'a repeated answer: ' + arm)
    # round 1's receipts name neither a device nor an arm's own requests, because there was one of each
    return dict(receipt, device=receipt.get('device', 'cpu'), requests=receipt.get('requests', receipt['data'])), {r['id']: r for r in rows}


def read(run, marks, requests, round1=None, made=HERE/'made'):
    plan = planned(made)
    refuse(set(marks) != set(plan), f'the plan has other arms: {sorted(set(marks) ^ set(plan))}')
    refuse(round1 and Path(round1).resolve() == Path(run).resolve(), 'round 1 is another run')
    asked = [json.loads(x) for x in requests.read_text().splitlines()]
    base = {r['id']: r['messages'][-1]['content'].rsplit(MARK, 1)[0] for r in asked}
    refuse(not len(base) == len(asked) == COUNT, f'the round has {COUNT} questions')
    old = {'few', 'stock'} if round1 else set()
    found = {a: load(round1 if a in old else run, a) for a in marks}
    lora, said = found['lora']
    shown = found['few'][0]['examples']
    refuse(shown is None, '`few` saw no examples')
    refuse(lora['data'] != sha256(requests.read_bytes()).hexdigest(), 'the questions are not the ones this run was asked')
    for a, (receipt, answers) in found.items():
        refuse(set(answers) != set(base) or set(marks[a]) != set(base) or any(type(v) is not bool for v in marks[a].values()), f'{a} needs one answer and one mark for each of the {COUNT} questions')
        wrong = [k for k in (*ALIKE, 'device') if receipt[k] != lora[k]]
        refuse(wrong, f'{a} is not an arm of this round: {wrong}')
        want = dict(plan[a], requests=plan[a]['requests'] or lora['data'], examples=shown if plan[a]['examples'] else None, adapter=LORA if a == 'lora' else None)
        wrong = [k for k, v in want.items() if receipt[k] != v]
        refuse(wrong, f'{a} did not run as planned: {wrong}')
        # the arms of one process name each other in the order of their turns, so an arm from elsewhere, or one without marks, shows here
        refuse(a not in old and (receipt['orders'] != lora['orders'] or receipt['modules'] != lora['modules']), f'{a} was not run beside the LoRA')
    refuse(set(lora['orders'][0]) != set(marks) - old, 'an arm that ran has no marks, or one with marks did not run')
    if old:
        first, before = load(round1, 'lora')
        text = lambda rows: {i: (r['answer'], r['answer_tokens'], r['steps']) for i, r in rows.items()}
        refuse(lora['device'] != 'cpu', 'answers from the CPU and the GPU do not mix')
        refuse([k for k in (*ALIKE, *SAME) if first[k] != lora[k]] or any(found[a][0]['orders'] != first['orders'] for a in old), "round 1's LoRA had other settings, or its arms are from two runs")
        refuse(text(before) != text(said), 'the LoRA does not repeat round 1, so `few` and `stock` have to be run again')
    ids, reading = sorted(base), {}
    for a, (receipt, answers) in found.items():
        once = sum({base[i]: r['shared_tokens'] for i, r in answers.items()}.values())  # each database's opening, counted once
        reading[a] = dict(once=once, again=receipt['shared_tokens'] - once, for_each_question=sum(r['prompt_tokens'] - r['shared_tokens'] for r in answers.values()), seconds=round(receipt['serve_ns']/1e9))
    marks = {a: [m[i] for i in ids] for a, m in marks.items()}
    out = verdict(marks, {a: sum(r['steps'] for r in answers.values()) for a, (_, answers) in found.items()})
    return out | dict(device=lora['device'], reused=sorted(old), decides_nothing=dict(
        read=reading, by_database={a: by_database(marks['lora'], marks[a], [base[i] for i in ids]) for a in marks if a != 'lora'}))


# ---- chance ----
N, normal = 128, NormalDist()
RIGHT, WRONG = 109, 19      # the LoRA's marks in round 1. On the GPU they may differ a little
FEW = 93/109, 4/19          # how often `few` was right where the LoRA was right, and where it was wrong (109 right, 97 right, 16 won, 4 lost)


def rates(total):
    """The two rates of an arm that would get `total` right on average: those of `few`, moved by the same amount on the normal scale."""
    low, high = -4., 4.
    for _ in range(60):
        mid = (low + high)/2
        a, b = (normal.cdf(normal.inv_cdf(p) + mid) for p in FEW)
        low, high = (mid, high) if RIGHT*a + WRONG*b < total else (low, mid)
    return normal.inv_cdf(a), normal.inv_cdf(b)


def draw(rng, totals, alike):
    """Marks of new stock arms, and of `few` and `stock` with the counts they had. `alike` is how much two stock arms share beyond what the LoRA's marks explain."""
    cuts, common = [rates(t) for t in totals], [rng.gauss(0, 1)*alike**.5 for _ in range(N)]
    own = lambda: [x + rng.gauss(0, 1)*(1 - alike)**.5 for x in common]
    known = {}
    for name, counts in (('few', (93, 4)), ('stock', (86, 6))):  # how many it had right where the LoRA was right, and where it was wrong
        x, known[name] = own(), [False]*N
        for part, count in zip((range(RIGHT), range(RIGHT, N)), counts):
            for q in sorted(part, key=x.__getitem__)[:count]:
                known[name][q] = True
    return known, [[x < cut[q >= RIGHT] for q, x in enumerate(own())] for cut in cuts]


def chance():
    rng, lora = random.Random(0), [q < RIGHT for q in range(N)]
    print('Coin toss, questions on which the two differ: the smallest lead at most 1 in 20')
    for d in (8, 12, 16, 20, 24, 28):
        print(f'  {d}:', min(2*w - d for w in range(d + 1) if luck(w, d - w) <= LUCK))
    print('\nIf nothing helps stock: the best of `few`, fixed at 97, and new arms that are each 97 on average, 4,000 draws')
    print('  alike   two arms differ on   with 1 new arm   with 3   with 4')
    for alike in (.3, .6, .8, .9):
        sets = [draw(rng, [97]*4, alike) for _ in range(4000)]
        differ = mean(sum(a != b for a, b in zip(new[0], new[1])) for _, new in sets)
        print(f'  {alike}   {differ:14.1f}   ', '   '.join(f'{mean(max(97, *map(sum, new[:k])) for _, new in sets) - 97:+9.1f}' for k in (1, 3, 4)))
    print('\nHow often the rule says each thing, 4,000 draws, alike 0.8. `told`, `best` and `both` are each as good as the first column says')
    print('  those three  fast   skill   cost  owner   drop')
    written = dict(lora=33, stock=296, few=298, told=300, best=350, both=300, fast=34)
    for others, fast in ((97, 90), (97, 97), (103, 90), (103, 97), (103, 103), (109, 90), (109, 97), (109, 103), (109, 109), (112, 90), (112, 97), (115, 90), (115, 97)):
        count = dict.fromkeys(('skill', 'cost', 'owner', 'drop'), 0)
        for _ in range(4000):
            known, new = draw(rng, [others]*3 + [fast], .8)
            said = verdict(dict(zip(('told', 'best', 'both', 'fast'), new), lora=lora, **known), written)['verdict']
            count[next(k for k in count if k in said)] += 1
        print(f'  {others:10}   {fast:4}', '  '.join(f'{100*v/4000:4.0f}%' for v in count.values()))
    print('\nRound 1 kept the LoRA at a lead of 12 or more, so its lead is partly luck. Its lead over `few` when it is kept, by its true lead')
    for true in (6, 9, 12):
        # both arms drawn afresh: they differ on 20 of 128 on average
        up, kept = (20 + true)/2/N, []
        for _ in range(20000):
            u = [rng.random() for _ in range(N)]
            won, lost = sum(x < up for x in u), sum(x > 1 - (20 - true)/2/N for x in u)
            if won - lost >= 12 and luck(won, lost) <= LUCK:
                kept.append(won - lost)
        print(f'  true lead {true}: kept {100*len(kept)/20000:.0f}% of the time, with a mean lead of {mean(kept):.1f}')
    print('\nQuestions for a blind test, one side, 1 in 20, found 8 times in 10, if the two differ on 16% of them')
    for lead in (4, 6, 8, 10):
        d, gap = .16, lead/128
        n = (normal.inv_cdf(.95)*d**.5 + normal.inv_cdf(.8)*(d - gap**2)**.5)**2/gap**2
        print(f'  true lead {lead} of 128: {n:.0f}')


if __name__ == '__main__':
    if sys.argv[1:] == ['--chance']:
        chance()
    else:
        run, marks, requests, *round1 = map(Path, sys.argv[1:])
        print(json.dumps(read(run, json.loads(marks.read_text()), requests, *round1), indent=1))
