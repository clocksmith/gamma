"""Early rejection for NEW bin studies only. See SCREEN.md. The pinned six-arm worker remains replayable."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import time

STOCK, SWIFT, FILE, STATE = 'stock-0.1', 'swift-0.1', 'file-0.1', 'state-0.1'
# The step bounds below depend on this decoder (wgsl/generate.py).
DECODER = '47762ae2694f232bdbfb19c2d13deb3056c38c8cb85b6e42421e71949d7857be'


def step_cap(window, prompt_length):
    # At most room + 1 thinking steps, three format tokens and ANSWER steps.
    # The pinned decoder sets room = window - prompt_length - ANSWER - 6.
    return window - prompt_length - 2


def impossible(steps, remaining, stock_room, elapsed):
    """Every tested arm needs strictly fewer steps. Only the replacement, or #3 on its own, also needs fewer seconds."""
    ceiling = steps[STOCK] + stock_room
    for arm in steps:
        if arm == STOCK:
            continue
        floor = steps[arm] + remaining[arm]  # even an immediate stop needs one decode step
        if floor >= ceiling:
            return dict(arm=arm, metric='steps', minimum=floor, stock_maximum=ceiling)
        timed = arm == FILE or arm == STATE and FILE not in steps  # beside a file, the teacher needs only the steps
        if timed and not remaining[STOCK] and elapsed[arm] >= elapsed[STOCK]:
            return dict(arm=arm, metric='serve_ns', minimum=elapsed[arm], stock_maximum=elapsed[STOCK])
    return None


def screen(b, args):
    """Run a rotating comparison on one resident model. No key, grading, rivals or follow-on dispatch."""
    check = b.check
    check(b.torch.get_num_threads() == 6 and b.sha(b.generate.__file__) == DECODER, 'worker or decoder')
    root = Path(os.environ['MODEL'])
    check(b.sha(root/'tokenizer.json') == b.TOKENIZER, 'tokenizer')
    tok = b.Tokenizer.from_file(str(root/'tokenizer.json'))
    t = b.think
    special = [tok.token_to_id(s) for s in (t.THINK, t.END, t.MODEL, t.TEXT, '<|content_model_end_sampling|>')]
    check(None not in special, 'special tokens')
    data = b.sha(args.requests)
    rows = [json.loads(x) for x in args.requests.read_text().splitlines()]
    n = len(rows)
    check(n and all(set(r) == {'id', 'set', 'depth', 'messages'} for r in rows), 'expected public bin requests')
    check(len({r['id'] for r in rows}) == n and 0 <= args.max_losses < n and args.answer > 0, 'ids or limits')
    batch = [(r['id'], b.prompt(tok, r, STOCK, args.window, args.answer)) for r in rows]
    caps = [step_cap(args.window, len(ids)) for _, ids in batch]
    arms = (STOCK, STATE if args.state else SWIFT, *((FILE,) if args.file else ()))
    check(all(b.ARMS[a][:2] == ('0.1', '') for a in arms), 'different prompts')
    folder = args.state or args.swift
    sources = {STOCK: None, arms[1]: folder/'adapter_model.safetensors'}
    if args.file:
        sources[FILE] = args.file
    pins = {a: b.sha(path) if path else None for a, path in sources.items()}
    b.cpu.guard(60)
    args.output.mkdir(mode=0o700)
    model = b.passes.Folded(root)
    layers = model.layers
    before = b.every(layers)
    stock = [dict(x) for x in layers]
    pairs = b.adapter.load(folder, b.SITES) if args.state else b.swift_pairs(folder)
    makers = {STOCK: None, arms[1]: lambda: b.adapter.Installed(layers, pairs)}
    if args.file:
        edit = b.compact.unpack(args.file.read_bytes())
        makers[FILE] = lambda: b.Written(layers, edit)
    turns = {a: b.Turn(makers[a]) for a in arms}
    practice = [json.loads(x) for x in Path('practice_hard.jsonl').read_text().splitlines()[:2]]
    b.generate.WINDOW, b.generate.ANSWER = args.window, args.answer
    width = b.generate.LANES
    steps, elapsed, remaining = dict.fromkeys(arms, 0), dict.fromkeys(arms, 0), dict.fromkeys(arms, n)
    orders, parity, reason = [], {}, None
    stock_room = sum(caps)

    def restored():
        check(len(model.layers) == len(stock) and all(x.keys() == y.keys() and all(x[k] is y[k] for k in x)
                                                       for x, y in zip(model.layers, stock)), 'layer references after undo')

    try:
        for a in arms:
            (args.output/a).mkdir(mode=0o700)
            with b.Turn(makers[a]):
                parity[a] = b.passes.qualify(model, tok, practice)
            restored()
            check(b.every(model.layers) == before, 'undo after parity')
        for i in range(0, n, width):
            chunk = batch[i:i + width]
            orders.append([])
            for a in b.rotation(arms, i // width):
                start = b.clock()
                with turns[a]:
                    record = b.generate.serve(model, tok, chunk, special, args.output/a)
                elapsed[a] += b.clock() - start  # includes install and exact removal
                restored()
                count = len(chunk)
                check(record['requests'] == count and type(record['steps']) is int
                      and count <= record['steps'] <= sum(caps[i:i + width]), 'decoder counters')
                b.log(args.output/a/'batches.jsonl', record)
                orders[-1].append(a)
                remaining[a] -= count
                steps[a] += record['steps']
                print(a, n - remaining[a], '/', n, 'steps', steps[a], flush=True)
                if a == STOCK:
                    stock_room -= sum(caps[i:i + width])
                reason = impossible(steps, remaining, stock_room, elapsed)
                if reason:
                    break
            if reason:
                break
    finally:
        restored()
        check(b.every(model.layers) == before, 'bytes after undo')
    check(reason is not None or not any(remaining.values()), 'incomplete rotation')
    check(data == b.sha(args.requests) and all(not path or pins[a] == b.sha(path) for a, path in sources.items()), 'inputs changed')
    common = dict(model=b.cpu.PIN, tokenizer=b.TOKENIZER, torch=b.torch.__version__, weights=before, window=args.window,
                  answer_cap=args.answer, data=data, worker=b.sha(__file__), bins=b.sha(b.__file__), decoder=DECODER,
                  threads=6, lanes=width, orders=orders, prompts=sha256(''.join(str(p) for _, p in batch).encode()).hexdigest())
    records = {}
    for a in arms:
        out = args.output/a
        receipt = dict(**common, arm=a, level='0.1', added='', adapter_in=b.ARMS[a][2], adapter=pins[a],
                       weights_moved=turns[a].moved, count=n - remaining[a], steps=steps[a], parity=parity[a],
                       serve_ns=elapsed[a], switch_ns=turns[a].ns, cpu_seconds=time.process_time(),
                       answers=b.sha(out/'answers.jsonl') if remaining[a] < n else None)
        if reason:
            records[a] = receipt  # partial data must never look like a completed arm to a reader
        else:
            b.write(out/'receipt.json', receipt)
            records[a] = b.sha(out/'receipt.json')
    result = dict(status='stopped' if reason else 'sealed', reason=reason, skipped=remaining, count=n,
                  max_losses=args.max_losses, arms=records)
    b.write(args.output/'screen.json', result)
    print(result['status'], reason, 'screen.json', b.sha(args.output/'screen.json'), flush=True)
    return result


def parse(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('requests', type=Path)
    for name in ('window', 'answer', 'max-losses'):
        p.add_argument('--' + name, type=int, required=True)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--swift', type=Path)
    mode.add_argument('--state', type=Path)
    p.add_argument('--file', type=Path)
    args = p.parse_args(argv)
    if args.swift and not args.file:
        p.error('supply --file with --swift. --state takes a file or stands alone')
    return args


if __name__ == '__main__':
    options = parse()
    import bins
    with bins.torch.inference_mode():
        result = screen(bins, options)
    if result['status'] == 'stopped':
        raise SystemExit(3)
