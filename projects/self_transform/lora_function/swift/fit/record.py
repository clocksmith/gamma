"""The mean second moment of the inputs each of rank 4's 96 attention matrices sees, with rank 4 in, on development questions.

usage: record.py OUT.pt REQUESTS.jsonl LOCKED_RUN ADAPTER --skip N --count N
Runs on Jupiter from swift-write's folder, which holds write.py's worker files and Swift's loader as adapter.py. For each question
from --skip on, the prompt, rank 4's own locked thought and the answer are read in one pass with rank 4 installed, so each matrix
sees what it saw when rank 4 answered. The thought is read from LOCKED_RUN/r4/private.jsonl and must re-encode to the token hash in
LOCKED_RUN/r4/calls.jsonl, or the question is refused. Only the sums of x x^T and their counts leave the pass. OUT is drawn from
private thoughts, so it stays on Jupiter; only its hash and summary are published.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path

import torch

SITES = ('q_proj.linear', 'k_proj.linear', 'v_proj.linear', 'o_proj.linear')
MATMUL = ('matmul', '__matmul__')  # `a @ w.T` reaches the subclass as TensorBase.matmul, which is neither Tensor.__matmul__ nor torch.matmul


class Probe(torch.Tensor):
    """A stored matrix that adds the second moment of whatever is multiplied by its transpose. Results are plain tensors."""
    sums = {}  # data pointer: [key, sum of x x^T, count]

    @classmethod
    def __torch_function__(cls, func, types, args=(), kwargs=None):
        kwargs = kwargs or {}
        if func == torch.Tensor.T.__get__:  # a property's getter is a new wrapper object on each access, so == and not is
            with torch._C.DisableTorchFunctionSubclass():
                return func(*args).as_subclass(Probe)
        if getattr(func, '__name__', None) in MATMUL and len(args) == 2 and isinstance(args[1], Probe):
            entry = cls.sums.get(args[1].data_ptr())
            if entry is not None:
                x = args[0].detach().reshape(-1, args[0].shape[-1]).double()
                entry[1] += x.T @ x
                entry[2] += len(x)
        with torch._C.DisableTorchFunctionSubclass():
            return func(*args, **kwargs)


def watched(layers, keys):
    """Swap each named matrix for a probe on the same storage, and return the originals to put back."""
    kept = {}
    for block, site in keys:
        name = f'self_attn.{site}.weight'
        w = layers[block][name]
        kept[block, site] = w
        Probe.sums[w.data_ptr()] = [(block, site), torch.zeros(w.shape[1], w.shape[1], dtype=torch.float64), 0]
        layers[block][name] = w.as_subclass(Probe)
    return kept


def restore(layers, kept):
    for (block, site), w in kept.items():
        layers[block][f'self_attn.{site}.weight'] = w


def sequence(start, answer, call, thought, special):
    """What rank 4's turn fed the model, as think.serve feeds it."""
    think, end, reply, text = special
    if not call['think']['started']:
        return start + [text] + answer
    return start + [think] + thought + [end, reply, text] + answer


def execute(args):
    from tokenizers import Tokenizer

    import adapter
    from brief import prepare
    import cpu
    from common import check, inputs
    from passes import Folded
    import think
    check(torch.get_num_threads() == 6 and not args.out.exists(), 'worker configuration and a new OUT')
    root = Path(os.environ['MODEL'])
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT)]
    rows = inputs(args.requests)[args.skip:args.skip + args.count]
    check(len(rows) == args.count, 'count')
    prepared = prepare(tok, rows, 'full')
    calls = {r['id']: r for r in map(json.loads, (args.locked/'r4'/'calls.jsonl').read_text().splitlines())}
    texts = {r['id']: r['text'] for r in map(json.loads, (args.locked/'r4'/'private.jsonl').read_text().splitlines())}
    cpu.guard(60)
    model = Folded(root)
    stock = [dict(x) for x in model.layers]
    pairs = adapter.load(args.adapter, 4)
    keys = sorted(pairs)
    check(len(keys) == 96 and {s for _, s in keys} == set(SITES), 'rank 4 sites')
    tokens = 0
    with adapter.Installed(model.layers, pairs):
        kept = watched(model.layers, keys)
        try:
            for r in prepared:
                call = calls[r['id']]
                thought = tok.encode(texts[r['id']], add_special_tokens=False).ids
                check(sha256(str(thought).encode()).hexdigest() == call['think']['sha'], 'thought re-encoding ' + r['id'])
                ids = sequence(r['start'], r['answer'], call, thought, special)
                model.read(ids)
                tokens += len(ids)
                print(r['id'], len(ids), flush=True)
        finally:
            restore(model.layers, kept)
    check(all(x[k] is stock[i][k] for i, x in enumerate(model.layers) for k in x), 'undo')
    moments = {entry[0]: entry[1] / entry[2] for entry in Probe.sums.values()}
    counts = {entry[0]: entry[2] for entry in Probe.sums.values()}
    check(set(moments) == set(keys) and all(counts.values()), 'every matrix saw inputs')
    torch.save(dict(moments=moments, counts=counts, questions=[r['id'] for r in prepared], tokens=tokens), args.out)
    summary = dict(questions=len(prepared), tokens=tokens, out=sha256(args.out.read_bytes()).hexdigest(),
                   calls={f'{b}/{s}': counts[b, s] for b, s in keys})
    print(json.dumps(summary), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('out', type=Path)
    p.add_argument('requests', type=Path)
    p.add_argument('locked', type=Path)
    p.add_argument('adapter', type=Path)
    p.add_argument('--skip', type=int, required=True)
    p.add_argument('--count', type=int, required=True)
    args = p.parse_args()
    with torch.inference_mode():
        execute(args)
