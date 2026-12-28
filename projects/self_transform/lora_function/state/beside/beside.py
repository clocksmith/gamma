"""One compact file in two forms on one loaded model: written into the stored weights, or kept beside them. PLAN.md has the rule.

usage: beside.py OUT REQUESTS.jsonl EDIT.stlr      from a folder that holds BESIDE.sha256's files. Set MODEL to the checkpoint folder
Two sets of 12 questions, in the order written, beside, beside, written. If the two forms write different tokens on a set, the form that
came second answers it again at once, before the next set, with the first one's tokens forced. No key is needed, and only counts are printed.
"""
from hashlib import sha256
import inspect
import json
import os
from pathlib import Path
from statistics import median
import sys
from unittest.mock import patch

import torch

import bins
import compact
import cpu
import generate
import passes
import think
from common import check, clock, log, sha, write

PAIRS = (('written', 'beside'), ('beside', 'written'))  # the order of the forms on each set of 12
SIZE, WINDOW, ANSWER, ARM = 12, 1152, 64, 'file-0.1'
# The engine's five products that the file changes: (its own text, the same product with the side product added to it).
SIDE = (('(q @ att("q_proj.linear.weight").T)',
         't.addmm(q @ att("q_proj.linear.weight").T, q @ att("q_proj.linear.down"), att("q_proj.linear.up"))'),
        ('a @ att(pre + "linear.weight").T',
         't.addmm(a @ att(pre + "linear.weight").T, a @ att(pre + "linear.down"), att(pre + "linear.up"))'),
        ('(q @ att(rel + "linear.weight").T)',
         't.addmm(q @ att(rel + "linear.weight").T, q @ att(rel + "linear.down"), att(rel + "linear.up"))'),
        (' @ att(\n        "o_proj.linear.weight"\n    ).T',
         '\n    attn = t.addmm(attn @ att("o_proj.linear.weight").T, attn @ att("o_proj.linear.down"), att("o_proj.linear.up"))'))


def sided():
    """The engine's block with the side products in its own lines, plain and cached. No hook and no wrapper: two more tensor calls a product."""
    import textwrap
    source = textwrap.dedent(inspect.getsource(cpu.Model.block))
    for old, new in SIDE:
        check(source.count(old) == 1, 'engine source ' + old)
        source = source.replace(old, new)
    scope = dict(vars(cpu))
    exec(compile(source, 'sided_block', 'exec'), scope)
    with patch.object(inspect, 'getsource', lambda _: source):
        return scope['block'], think.cached_block()


def factors(change):
    """The few input directions, and the output directions with their gains, as the numbers that the products use."""
    gain, left, right = change
    return right.float().T.contiguous(), (left.double() * gain[:, None]).float().contiguous()


class Beside:
    """The stored matrices are never touched. The directions are decoded once, here, and lie next to them."""
    blocks = None

    def __init__(self, layers, blob):
        self.layers, self.blob, self.keys, self.extra, self.moved = layers, blob, [], 0, None

    def enter(self):
        edit = compact.unpack(self.blob)
        check(set(edit) == {(b, s) for b in range(len(self.layers)) for s in bins.SITES}, 'the file has to hold every matrix of the five kinds')
        for (block, site), change in edit.items():
            down, up = factors(change)
            check(self.layers[block][f'self_attn.{site}.weight'].shape == (up.shape[1], down.shape[0]), 'stored weight')
            for name, x in (('down', down), ('up', up)):
                self.layers[block][f'self_attn.{site}.{name}'] = x
                self.keys.append((block, f'self_attn.{site}.{name}'))
                self.extra += x.nbytes
        self.plain, self.cached = cpu.Model.block, think.Decoder.block
        cpu.Model.block, think.Decoder.block = Beside.blocks

    def leave(self):
        if hasattr(self, 'plain'):
            cpu.Model.block, think.Decoder.block = self.plain, self.cached
        for block, key in self.keys:
            del self.layers[block][key]
        self.keys = []


class Written:
    def __init__(self, layers, blob):
        self.layers, self.blob, self.extra, self.moved = layers, blob, 0, None

    def enter(self):
        self.edit = compact.unpack(self.blob)  # kept in use, since the undo takes the same steps back
        self.extra = sum(x.nbytes for change in self.edit.values() for x in change)
        self.moved = compact.apply(self.layers, self.edit, +1)

    def leave(self):
        if self.moved:  # apply puts everything back itself if it refuses
            compact.apply(self.layers, self.edit, -1)


FORMS = dict(written=Written, beside=Beside)


def timed(work):
    begin = clock()
    out = work()
    return out, clock() - begin


class Memory:
    """What this process holds beyond what it held at the start, at its highest since then. Linux only."""

    def __init__(self):
        Path('/proc/self/clear_refs').write_text('5')
        self.base = self.read('VmRSS:')

    @staticmethod
    def read(name):
        return int(Path('/proc/self/status').read_text().split(name)[1].split()[0]) * 1024

    def added(self):
        return self.read('VmHWM:') - self.base


class Tape:
    """Every greedy choice of a session, in order. Played back, another session is made to choose the same, and still does the work."""

    def __init__(self, model):
        self.model, self.choices = model, []

    def record(self, work):
        def top(h):
            self.choices.append(type(self.model).top(self.model, h))
            return list(self.choices[-1])
        with patch.object(self.model, 'top', top):
            return work()

    def play(self, work):
        left = iter(self.choices)

        def top(h):
            mine, forced = type(self.model).top(self.model, h), next(left)
            check(len(mine) == len(forced), 'the replay left the tape')
            return list(forced)
        with patch.object(self.model, 'top', top):
            out = work()
        check(next(left, None) is None, 'the replay ended early')
        return out


class Session:
    """The loaded model, the file, and the bytes that have to come back."""

    def __init__(self, model, blob):
        self.model, self.blob = model, blob
        self.stock = [dict(x) for x in model.layers]
        self.code = cpu.Model.block, think.Decoder.block
        self.start = bins.every(model.layers)

    def untouched(self, where):
        same = all(len(x) == len(s) and all(x[k] is s[k] for k in s) for x, s in zip(self.model.layers, self.stock))
        check(same and self.code == (cpu.Model.block, think.Decoder.block) and bins.every(self.model.layers) == self.start, 'not restored after ' + where)

    def use(self, form, work, where):
        """`work` with the file in: its result, and the seconds and memory of the switches. The check of the bytes is not in them."""
        change, memory = FORMS[form](self.model.layers, self.blob), Memory()
        try:
            _, into = timed(change.enter)
            switching = memory.added()
            out = work()
        finally:
            _, back = timed(change.leave)
        added = memory.added()
        _, looked = timed(lambda: self.untouched(where))
        return out, dict(in_ns=into, out_ns=back, check_ns=looked, tensor_bytes=change.extra, switch_added_bytes=switching, block_added_bytes=added, moved=change.moved)


class Heard:
    """The tokenizer as generate.serve uses it, to decode each lane's thought and then its answer. It keeps the token numbers."""

    def __init__(self, tok):
        self.tok, self.streams = tok, []

    def decode(self, ids, **how):
        self.streams.append(list(ids))
        return self.tok.decode(ids, **how)


def serve(model, tok, prompts, special, folder):
    """generate.serve, with every lane's token numbers in a file of their own. The clocks are inside generate.serve, so the file isn't timed."""
    heard = Heard(tok)
    record = generate.serve(model, heard, prompts, special, folder)
    check(len(heard.streams) == 2 * len(prompts), 'token streams')
    write(folder/'private_tokens.json', {rid: heard.streams[2 * n:2 * n + 2] for n, (rid, _) in enumerate(prompts)})
    return record


def said(folder):
    """What each lane wrote, by id: the token numbers of its thought and of its answer, its steps and how both ended."""
    tokens = json.loads((folder/'private_tokens.json').read_text())
    return {r['id']: (*tokens[r['id']], r['steps'], r['think']['closed'], r['ended']) for r in map(json.loads, (folder/'answers.jsonl').read_text().splitlines())}


def stock_answer(model, tok, row, special, folder):
    """One whole stock answer at once, and a hash of the numbers that the model computes for its prompt."""
    folder.mkdir(mode=0o700)
    ids = bins.prompt(tok, row, 'stock-0', WINDOW, ANSWER)
    serve(model, tok, [(row['id'], ids)], bins.marks(special, '0'), folder)
    return said(folder), sha256(model.read(ids).numpy().tobytes()).hexdigest()


def dispatch(layers, blob, times=30):
    """The side products of one step of 12 lanes, alone: 48 block visits of five products. With no directions only the calls are left.
    The file's two directions, repeated to 32, stand for a larger file: the numbers don't change the time."""
    edit, out = compact.unpack(blob), {}
    visits = [b for b in range(len(layers)) for _ in range(3 if 6 <= b < 18 else 1)]
    for name, keep, repeat in (('calls', 0, 1), ('all', None, 1), ('rank32', None, 16)):
        work = []
        for (block, site), change in edit.items():
            down, up = factors(change)
            down, up = down[:, :keep].repeat(1, repeat), up[:keep].repeat(repeat, 1)
            work.append((block, torch.ones(SIZE, down.shape[0]), torch.zeros(SIZE, up.shape[1]), down, up))
        by = {b: [w[1:] for w in work if w[0] == b] for b in range(len(layers))}

        def step():
            for b in visits:
                for x, y, down, up in by[b]:
                    torch.addmm(y, x @ down, up)
        step()
        out[name + '_ns'] = median(timed(step)[1] for _ in range(times))
    return out


@torch.inference_mode()
def session(model, tok, special, rows, blob, checks, out):
    """The whole run on a loaded model. Returns the receipt."""
    prompts = [[(r['id'], bins.prompt(tok, r, ARM, WINDOW, ANSWER)) for r in s] for s in (rows[:SIZE], rows[SIZE:2 * SIZE])]
    generate.WINDOW, generate.ANSWER = WINDOW, ANSWER
    Beside.blocks = sided()
    held = Session(model, blob)
    first = stock_answer(model, tok, rows[2 * SIZE], special, out/'stock-before')
    # Not timed: each form goes in once, passes the cached-reader check, and reads one prompt. That warms both.
    parity, numbers = {}, {'stock': model.read(prompts[0][0][1])}
    for form in FORMS:
        (parity[form], numbers[form]), _ = held.use(form, lambda: (passes.qualify(model, tok, checks), model.read(prompts[0][0][1])), 'the warm-up of ' + form)
    far = {f: float((numbers[f] - numbers['stock']).abs().max()) for f in FORMS}
    apart = float((numbers['written'] - numbers['beside']).abs().max())
    check(min(far.values()) > 0, 'a form changed nothing')
    print('largest difference between the forms', apart, 'and from stock', far, flush=True)
    blocks = []

    def block(which, form, how, run):
        folder = out/f'{len(blocks) + 1}-{form}'
        folder.mkdir(mode=0o700)
        record, switch = held.use(form, lambda: run(lambda: serve(model, tok, prompts[which], special, folder)), folder.name)
        blocks.append(dict(block=len(blocks) + 1, questions=which, form=form, how=how, **record, **switch, load=os.getloadavg()[0],
                           answers=sha(folder/'answers.jsonl'), tokens=sha(folder/'private_tokens.json')))
        log(out/'blocks.jsonl', blocks[-1])
        print(folder.name, how, 'steps', record['steps'], 'seconds', {k: round(blocks[-1][k + '_ns'] / 1e9, 2) for k in ('in', 'prefill', 'decode', 'out', 'check')}, flush=True)
        return said(folder)

    tokens, answers = [], []
    for which, (one, two) in enumerate(PAIRS):
        tape = Tape(model)
        a, b = block(which, one, 'natural', tape.record), block(which, two, 'natural', lambda work: work())
        tokens.append(sum(a[i] == b[i] for i in a))
        answers.append(sum(a[i][1] == b[i][1] for i in a))
        if tokens[-1] < len(a):  # at once, so that the two blocks compared stay close in time
            check(block(which, two, 'replay', tape.play) == a, 'the replay wrote other tokens')
    last = stock_answer(model, tok, rows[2 * SIZE], special, out/'stock-after')
    check(first[0] == last[0], 'the stock answer changed')
    return dict(blocks=blocks, parity=parity, apart=apart, far=far, stock_repeated=True, stock_numbers_equal=first[1] == last[1], weights=held.start,
                same_tokens=tokens, same_answers=answers, dispatch=dispatch(model.layers, blob))


def execute(out, requests, file):
    from tokenizers import Tokenizer
    from inkling import TOKENIZER
    check(torch.get_num_threads() == 6, 'worker configuration')
    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT, '<|content_model_end_sampling|>')]
    check(all(x is not None for x in special), 'special tokens')
    rows = [json.loads(x) for x in requests.read_text().splitlines()]
    checks = [json.loads(x) for x in Path('practice_hard.jsonl').read_text().splitlines()[:2]]
    cpu.guard(60)
    out.mkdir(mode=0o700)
    receipt = session(passes.Folded(root), tok, special, rows, file.read_bytes(), checks, out)
    write(out/'receipt.json', receipt | dict(
        model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, threads=6, lanes=SIZE, window=WINDOW, answer_cap=ANSWER, data=sha(requests),
        file=sha(file), file_bytes=file.stat().st_size, worker=sha(__file__), decoder=sha(generate.__file__)))
    print('done. Replies equal token for token, by set:', receipt['same_tokens'], 'answers equal:', receipt['same_answers'], flush=True)


if __name__ == '__main__':
    execute(*map(Path, sys.argv[1:]))
