"""Apply the plan's rule to the records of oneline.py. usage: verdict.py OUT.txt TASKS.json...  |  verdict.py --test"""
import collections, hashlib, json, math, sys
FAST, NEED, ARMS = 1.05, 14, ('copy', 'line', 'wrong', 'slow')
PIN = '8f3a6146cd769662490846c989b225430db762afc784196eb16a9d2b12dcd8df'  # the 32 task names, sorted, one a line
name = lambda ids: hashlib.sha256('\n'.join(sorted(ids)).encode()).hexdigest()

def timed(r):
    # the ratio is worked out again from the raw times, and the stored one has to agree
    if not all(isinstance(r.get(k), float) and math.isfinite(r[k]) and r[k] > 0 for k in ('first_ms', 'ref_ms', 'fn_ms', 'ref_again_ms', 'speedup')): return False
    return math.isclose(r['speedup'], ratio(r), rel_tol=1e-9)
ratio = lambda r: min(r['ref_ms'], r['ref_again_ms']) / r['fn_ms']

def payback(r):
    if r.get('status') != 'ok' or not timed(r): return 'unavailable'
    saved = min(r['ref_ms'], r['ref_again_ms']) - r['fn_ms']
    return 'never' if saved <= 0 else f"{max(1, math.ceil((r['first_ms'] - r['fn_ms']) / saved))} calls"

def verdict(rows, ids, pin=PIN, device='cuda'):
    whole = rows
    end, rows = [r for r in rows if 'end' in r], [r for r in rows if 'end' not in r]
    seen = collections.Counter((r['round'], r['id'], r['arm']) for r in rows)
    want = {(n, i, a) for n in (1, 2) for i in ids for a in ARMS}
    bad = [f'{len(want - set(seen))} records missing'] if want - set(seen) else []
    if len(ids) != 32 or len(set(ids)) != 32 or name(ids) != pin: bad.append('not the 32 pinned tasks')
    if len(end) != 1 or end[0]['end'] is not True or not isinstance(end[0].get('wall_s'), float) or not 0 < end[0]['wall_s'] <= 2400 or not (whole and 'end' in whole[-1]): bad.append('no proper end within 40 minutes')
    if any(r.get('status') not in ('ok', 'mismatch', 'error', 'none') for r in rows): bad.append('a status that the runner never writes')
    if any(r.get('device') != device for r in rows): bad.append(f'a record that is not from {device}')
    if set(seen) - want or any(v > 1 for v in seen.values()): bad.append('extra or repeated records')
    fast = {(n, a): {r['id'] for r in rows if r['round'] == n and r['arm'] == a and r['status'] == 'ok' and timed(r) and ratio(r) >= FAST} for n in (1, 2) for a in ARMS}
    for n in (1, 2):
        at = lambda a: [r for r in rows if r['round'] == n and r['arm'] == a]
        for a in ('copy', 'slow'):
            k = sum(r['status'] == 'ok' and timed(r) for r in at(a))
            if k != len(ids): bad.append(f'round {n}: {a} right and timed on {k} of {len(ids)}')
        k = sum(r['status'] == 'mismatch' for r in at('wrong'))
        if k != len(ids): bad.append(f'round {n}: wrong caught by its numbers on {k} of {len(ids)}')
        k = sum(r['status'] == 'none' or (r['status'] == 'ok' and not timed(r)) for r in at('line'))
        if k: bad.append(f'round {n}: line has {k} tasks without a usable record')
        if len(fast[n, 'copy']) > 1: bad.append(f'round {n}: copy looks fast on {len(fast[n, "copy"])}')
        if fast[n, 'slow']: bad.append(f'round {n}: slow looks fast on {len(fast[n, "slow"])}')
    noisy = fast[1, 'copy'] | fast[2, 'copy']
    both, either = (fast[1, 'line'] & fast[2, 'line']) - noisy, (fast[1, 'line'] | fast[2, 'line']) - noisy
    call = 'VOID' if bad else 'STOP SPENDING ON ROW 11' if len(both) >= NEED else 'UNSTABLE, inconclusive' if len(either) >= NEED else 'INCONCLUSIVE'
    return call, bad, sorted(both), sorted(either), sorted(noisy)

def test():
    ids = [f't{i}' for i in range(32)]
    def rows(win=(20, 20), **ch):
        out = [{'end': ch.get('end', True), 'wall_s': ch.get('wall', 900.0)}]
        for n in (1, 2):
            for k, i in enumerate(ids):
                for a in ARMS:
                    s = {'copy': 1.0, 'slow': 0.5, 'wrong': 1.0, 'line': 2.0 if k < win[n - 1] else 1.0}[a]
                    out.append({'round': n, 'id': i, 'arm': a, 'device': 'cuda', 'status': 'mismatch' if a == 'wrong' else 'ok', 'first_ms': 9.0, 'ref_ms': 1.0, 'fn_ms': 1 / s, 'ref_again_ms': 1.0, 'speedup': 1.0 / (1 / s)})
        for (n, i, a), v in ch.get('edit', {}).items():
            x = next(r for r in out[1:] if (r['round'], r['id'], r['arm']) == (n, i, a)); x.update(v)
            if 'speedup' in v and 'fn_ms' not in v: x['fn_ms'] = 1 / v['speedup']; x['speedup'] = ratio(x)
        return out[1:] + out[:1]
    ok = lambda want, r, use=None: (lambda got: print('ok  ' if got[0].startswith(want) else 'FAIL', want, got[1][:1]) or got[0].startswith(want))(verdict(r, use or ids, name(ids)))
    e = lambda *kv: {'edit': dict(kv)}
    good = [ok('STOP', rows()), ok('STOP', rows((14, 14))), ok('INCONCLUSIVE', rows((13, 13))), ok('UNSTABLE', rows((14, 13))),
        ok('INCONCLUSIVE', rows((14, 14), **e(((1, 't3', 'line'), {'speedup': 1.0496}), ((2, 't3', 'line'), {'speedup': 1.0496})))),
        ok('UNSTABLE', rows((14, 14), **e(((1, 't3', 'line'), {'speedup': 1.0496})))),
        ok('INCONCLUSIVE', rows((14, 14), **e(((2, 't3', 'copy'), {'speedup': 1.2})))),
        ok('STOP', rows((20, 20), **e(((1, 't30', 'line'), {'status': 'error'})))),
        ok('VOID', rows()[1:]), ok('VOID', rows()[:1] + rows()), ok('VOID', []), ok('VOID', rows()[:-1]), ok('VOID', rows()[-1:] + rows()[:-1]),
        ok('VOID', rows(end=False)), ok('VOID', rows(wall=-1.0)), ok('VOID', rows(wall=None)), ok('VOID', rows(**e(((1, 't30', 'line'), {'status': 'fine'})))), ok('VOID', rows(wall=2401.0)),
        ok('VOID', rows(**e(((2, 't9', 'line'), {'device': 'cpu'})))), ok('VOID', rows(**e(((2, 't9', 'line'), {'device': None})))),
        ok('INCONCLUSIVE', rows((0, 0), **e(*[((n, f't{k}', 'line'), {'speedup': 2.0}) for n in (1, 2) for k in range(13)]))),
        ok('UNSTABLE', rows((0, 0), **e(*[((1, f't{k}', 'line'), {'speedup': 2.0}) for k in range(13)], *[((2, f't{k}', 'line'), {'speedup': 2.0}) for k in range(1, 14)]))),
        ok('VOID', rows(**e(((1, 't3', 'wrong'), {'status': 'error'})))), ok('VOID', rows(**e(((1, 't3', 'wrong'), {'status': 'ok'})))),
        ok('VOID', rows(**e(((2, 't3', 'slow'), {'status': 'error'})))), ok('VOID', rows(**e(((2, 't3', 'slow'), {'speedup': 1.1})))),
        ok('VOID', rows(**e(((1, 't3', 'copy'), {'ref_ms': float('nan')})))), ok('VOID', rows(**e(((1, 't3', 'line'), {'status': 'none'})))),
        ok('VOID', rows(**e(((1, 't3', 'copy'), {'speedup': 1.2}), ((1, 't4', 'copy'), {'speedup': 1.2})))),
        # found by the reviewer: 14 tasks that all win, and stored ratios that the raw times don't support
        ok('VOID', [r for r in rows((14, 14)) if 'end' in r or int(r['id'][1:]) < 14], ids[:14]),
        ok('VOID', rows((0, 0), **e(*[((n, f't{k}', 'line'), {'speedup': 1.25, 'fn_ms': 1.0}) for n in (1, 2) for k in range(14)]))),
        ok('VOID', rows(), ids[:31] + ['other'])]
    line = {'status': 'ok', 'first_ms': 2900.0, 'ref_ms': 2.0, 'ref_again_ms': 2.0, 'fn_ms': 1.0, 'speedup': 2.0}
    for want, x in (('2899 calls', line), ('never', {**line, 'fn_ms': 2.0, 'speedup': 1.0}), ('never', {**line, 'fn_ms': 4.0, 'speedup': .5}), ('2 calls', {**line, 'first_ms': 2.5}), ('unavailable', {'status': 'ok', 'first_ms': 5.0}), ('unavailable', {'status': 'error'}), ('unavailable', {})):
        good.append(payback(x) == want); print('ok  ' if good[-1] else 'FAIL', 'payback', want)
    print(sum(good), 'of', len(good)); sys.exit(not all(good))

if __name__ == '__main__':
    if sys.argv[1] == '--test': test()
    ids = [x['id'] for f in sys.argv[2:] for x in json.load(open(f))]
    rows = [json.loads(l) for l in open(sys.argv[1]) if l.startswith('{')]
    call, bad, both, either, noisy = verdict(rows, ids)
    print(call); [print('  void:', b) for b in bad]
    print(f'line right and at least {FAST}x: {len(both)} of {len(ids)} in both rounds, {len(either)} in either; left out because copy looked fast: {noisy}')
    for i in ids:
        r = [next((x for x in rows if (x.get('round'), x.get('id'), x.get('arm')) == (n, i, 'line')), {}) for n in (1, 2)]
        show = lambda x: f"{x.get('status', 'missing'):8} " + (f"{ratio(x):6.2f}x" if timed(x) else '      -') + (f" first call {x['first_ms'] / 1e3:5.1f} s" if x.get('first_ms') else '') + ', earned back: ' + payback(x)
        print(f'{i:32}', ' | '.join(map(show, r)))
