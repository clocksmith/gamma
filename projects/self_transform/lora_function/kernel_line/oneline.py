"""One fixed line against a kernel-writing LoRA: is torch.compile(reference) right, and how fast is it?

usage: oneline.py TASKS.json... --device cuda|cpu [--part I/N] [--rounds 2] [--stop-min 40] [--check]
Each task runs alone in its own process, with the author's inputs (seeded), tolerances, warm-up and 20 timed runs.
Round 2 takes the tasks and the arms in the opposite order. --check: is it right only, one round, no timing.
Every record has a status: ok, mismatch (the numbers differ), error (it raised), or none (the process gave no record)."""
import json, os, statistics, subprocess, sys, tempfile, time

ARMS = {
    'copy': 'kernel_fn = ref_fn',
    'line': 'kernel_fn = torch.compile(ref_fn)',
    'wrong': 'def kernel_fn(*a, **k):\n    r = ref_fn(*a, **k)\n    f = lambda t: t + (0.1 if t.dtype.is_floating_point else 1)\n    return tuple(map(f, r)) if isinstance(r, tuple) else f(r)',
    'slow': 'def kernel_fn(*a, **k):\n    ref_fn(*a, **k); return ref_fn(*a, **k)',
}

def child(item, arms, device, check):
    import types, torch
    if device == 'cuda': assert torch.cuda.is_available(), 'no GPU'
    torch.set_num_threads(4)
    task = sys.modules['task'] = types.ModuleType('task')  # the compiler looks the function's module up by name
    ns = task.__dict__
    src = 'import torch, torch.nn.functional as F\n' + item['ref_code'] + '\n' + item['inputs_code']
    if device == 'cpu': src = src.replace('"cuda"', '"cpu"').replace("'cuda'", "'cpu'")
    exec(compile(src, item['id'], 'exec'), ns)
    ref = ns['ref_fn']
    def make(scale): torch.manual_seed(0); return ns['make_inputs'](scale=scale)  # the task may seed again itself
    sync = torch.cuda.synchronize if device == 'cuda' else (lambda: None)
    def same(o, r):
        if isinstance(r, tuple): return isinstance(o, tuple) and len(o) == len(r) and all(same(a, b) for a, b in zip(o, r))
        if o.shape != r.shape: return False
        return torch.allclose(o.float(), r.float(), rtol=2e-2, atol=2e-2) if r.dtype.is_floating_point else torch.equal(o, r)
    def clock(f, a):
        for _ in range(5): f(*a)
        sync(); ts = []
        for _ in range(20):
            t0 = time.perf_counter(); f(*a); sync(); ts.append((time.perf_counter() - t0) * 1e3)
        return statistics.median(ts)
    def one(arm):
        # setup and first call, alone: the inputs are ready, the function has run once, and the compile caches are empty
        a = make(scale=1.0); ref(*a); sync()
        t = time.perf_counter(); exec(compile(ARMS[arm], arm, 'exec'), ns); fn = ns['kernel_fn']; fn(*a); sync()
        out = {'first_ms': (time.perf_counter() - t) * 1e3}
        for s in item.get('private_scales', [1.0, 10.0]):
            b = make(scale=s)
            if not same(fn(*b), ref(*b)): return {'status': 'mismatch', **out}
        if check: return {'status': 'ok', **out}
        # the given function is timed before and after; the faster of the two counts against the arm. Nothing is rounded.
        r1, c, r2 = clock(ref, a), clock(fn, a), clock(ref, a)
        return {'status': 'ok', **out, 'ref_ms': r1, 'fn_ms': c, 'ref_again_ms': r2, 'speedup': min(r1, r2) / c}
    for arm in arms:
        try: r = one(arm)
        except Exception as e: r = {'status': 'error', 'error': f'{type(e).__name__}: {str(e)[:160]}'}
        print('R ' + json.dumps({'id': item['id'], 'arm': arm, 'device': device, **r}), flush=True)

def main(args):
    opt = lambda k, d: args[args.index(k) + 1] if k in args else d
    device, check, stop = opt('--device', None), '--check' in args, float(opt('--stop-min', 40)) * 60
    part, of = map(int, opt('--part', '0/1').split('/'))
    if device not in ('cuda', 'cpu'): sys.exit('--device cuda or --device cpu')
    items = [x for f in args if f.endswith('.json') for x in json.load(open(f))][part::of]
    start = time.time()
    for rnd in range(1, 2 if check else int(opt('--rounds', 2)) + 1):
        back = rnd % 2 == 0
        for item in items[::-1] if back else items:
            arms = list(ARMS)[::-1] if back else list(ARMS)
            got, why, left = [], 'stopped: out of time', stop - (time.time() - start)
            if left > 0:
                with tempfile.TemporaryDirectory() as d:
                    env = {**os.environ, 'TORCHINDUCTOR_CACHE_DIR': d + '/inductor', 'TRITON_CACHE_DIR': d + '/triton', 'TMPDIR': d}
                    p = subprocess.Popen([sys.executable, os.path.abspath(__file__), '--child'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
                    try: out, err = p.communicate(json.dumps([item, arms, device, check]), timeout=min(300, left))
                    except subprocess.TimeoutExpired: p.kill(); out, _ = p.communicate(); err = f'timeout after {min(300, left):.0f} s'
                    got = [json.loads(l[2:]) for l in out.splitlines() if l.startswith('R ')]  # all of them, so a repeat shows
                    why = err[-160:]
            got += [{'id': item['id'], 'arm': a, 'device': device, 'status': 'none', 'error': why} for a in arms if a not in {r['arm'] for r in got}]
            for r in got: print(json.dumps({'round': rnd, **r}), flush=True)
    print(json.dumps({'end': True, 'wall_s': time.time() - start}), flush=True)

if __name__ == '__main__':
    if sys.argv[1] == '--child': child(*json.loads(sys.stdin.read()))
    else: main(sys.argv[1:])
