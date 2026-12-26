"""A second judge, written by 1A from RULES.md and SCHEMA.md alone, before desk.py was opened. It has to agree with desk.decide on every draw."""
import random
import sys
sys.path.insert(0, sys.argv[1])


def judge(f):
    f = {k: f.get(k) for k in ('days', 'channel', 'receipt', 'member', 'handoff', 'used', 'box', 'kind', 'price')}
    end = lambda action: dict(action=action, fee='none', sign='none')
    days, online = f['days'], f['channel'] == 'online'
    if days is None: return end('ask')
    if days > 60: return end('decline')
    if f['channel'] is None or f['receipt'] is None: return end('ask')
    if not online and not f['receipt']:
        if days > 14: return end('decline')
        if f['member'] is None: return end('ask')
        if not f['member']: return end('decline')
    action = 'refund' if f['receipt'] else 'credit'
    if days > 21 and not (online and not f['receipt']): action = 'exchange'
    if online:
        if f['handoff'] is None: return end('ask')
        if f['handoff'] == 'delivery' and days <= 7: action = 'exchange'
    fee = 'none'
    if f['used'] is None: return end('ask')
    if f['used']: fee = 'service'
    if f['box'] is None: return end('ask')
    if not f['box'] and not (f['used'] and days > 21): fee = 'packing'
    if f['member'] is None: return end('ask')
    if f['member'] and f['receipt'] and not (f['used'] and not f['box']): fee = 'none'
    if f['kind'] is None: return end('ask')
    if f['used'] and f['kind'] == 'machine': fee = 'service'
    sign = 'mechanic' if f['kind'] == 'machine' else 'clerk'
    if f['price'] is None: return end('ask')
    if f['price'] >= 120: sign = 'manager'
    if online and f['handoff'] == 'pickup' and f['receipt']: sign = 'clerk'
    return dict(action=action, fee=fee, sign=sign)


if __name__ == '__main__':
    import desk
    rng, wrong, n = random.Random(20261226), 0, 100_000
    for _ in range(n):
        f = desk.draw(rng)
        wrong += judge(f) != desk.decide(f)
    print('draws', n, 'differ', wrong)
