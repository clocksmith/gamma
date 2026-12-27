"""G3-SCREEN.md's table on made-up cases, and a stand-in desk for test_g3_count.py. usage: g3_made_up.py

decide() is written from RULES.md. draw() is my guess at how often each fact occurs, not the author's. No case, message or answer of the test is used, and no model.
"""
import json
import random

import g3_count

ENDS = {x: dict(action=x, fee='none', sign='none') for x in ('ask', 'decline')}
read = lambda reply: json.loads(reply)
write = lambda facts, rng, bank: f'{bank} {rng.random()} {json.dumps(facts)}'  # stands in for a message


def decide(f):
    days, online, receipt = f['days'], f['channel'] == 'online', f['receipt']
    if days is None or days > 60:
        return ENDS['ask' if days is None else 'decline']
    if f['channel'] is None or receipt is None:
        return ENDS['ask']
    if not online and not receipt:
        if days > 14 or f['member'] is False:
            return ENDS['decline']
        if f['member'] is None:
            return ENDS['ask']
    if any(f[k] is None for k in ('used', 'box', 'member', 'kind', 'price')) or online and f['handoff'] is None:
        return ENDS['ask']
    action = 'refund' if receipt else 'credit'
    if days > 21 and not (online and not receipt) or online and f['handoff'] == 'delivery' and days <= 7:
        action = 'exchange'
    fee = 'service' if f['used'] else 'none'
    if not f['box'] and not (f['used'] and days > 21):
        fee = 'packing'
    if f['member'] and receipt and not (f['used'] and not f['box']):
        fee = 'none'
    if f['used'] and f['kind'] == 'machine':
        fee = 'service'
    sign = 'manager' if f['price'] >= 120 else 'mechanic' if f['kind'] == 'machine' else 'clerk'
    if online and f['handoff'] == 'pickup' and receipt:
        sign = 'clerk'
    return dict(action=action, fee=fee, sign=sign)


def draw(rng, missing=.03):
    low, high = rng.choice(((1, 7), (8, 14), (15, 21), (22, 60), (22, 60), (61, 90)))
    f = dict(days=rng.randint(low, high), channel=rng.choice(('store', 'online')), receipt=rng.random() < .65, member=rng.random() < .5, handoff=rng.choice(('pickup', 'delivery')),
             used=rng.random() < .5, box=rng.random() < .5, kind=rng.choice(('tool', 'machine')), price=rng.randint(15, 300))
    f = {k: None if rng.random() < missing else v for k, v in f.items()}
    return f | (dict(handoff=None) if f['channel'] != 'online' else {})


if __name__ == '__main__':
    rng = random.Random(5)
    cases = {i: draw(rng) for i in range(400)}
    key, barred, pool = {i: decide(c) for i, c in cases.items()}, {json.dumps(c) for c in cases.values()}, {}
    while len(pool) < 1200:  # no case twice, and none of those asked
        case = draw(rng)
        if json.dumps(case) not in barred:
            pool[json.dumps(case)] = case
    taught = [*pool.values()], [*map(decide, pool.values())]
    print('True facts, made-up cases. Share right, mean over libraries')
    for count, libraries in ((32, 20), (100, 20), (300, 20), (1200, 1)):
        t = g3_count.learned(taught, count, libraries, cases, key)
        print(f"{count:5} lessons: program {t['program']/400:.0%}, nearest lesson copied {t['nearest_lesson_copied']/400:.0%}", flush=True)
