"""CPU implementation. Keep the last visible conversation in memory throughout each trial."""
from hashlib import sha256
import os
from pathlib import Path
import resource
import sys
import time

import torch
from tokenizers import Tokenizer
from protocol import load
from common import check, clock, compact, sha, write
from session import session
from wide import Model, PIN, guard

TOKENIZER = 'b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'


def raw(t):
    check(t.device.type == 'cpu' and t.is_contiguous(), 'tensor layout')
    return memoryview(t.view(torch.uint8).numpy()).cast('B')


def parameters(model):
    h = sha256()
    total = 0
    for key, tensor in sorted(model.d.items()):
        h.update(compact([key, str(tensor.dtype), list(tensor.shape)]).encode())
        buf = raw(tensor.reshape(-1))
        h.update(buf)
        total += buf.nbytes
    return dict(digest=h.hexdigest(), entries=len(model.d), bytes=total)


@torch.inference_mode()
def execute(phase):
    first = clock()
    guard(60)
    check(phase in ('live', 'cold') and __debug__ and torch.get_num_threads() == 6, 'phase')
    base = Path(phase)
    rows = load(base/'work.json')
    jobs = load(base/'jobs.json')
    answers = load(base/'answers.json') if phase == 'cold' else None
    check(len(rows) == len(jobs) == 20 and {r['id'][:3] for r in rows} == set(jobs), 'job coverage')
    out = base/'out'
    out.mkdir(mode=0o700)
    weights = Path(os.environ['MODEL'])
    check(sha(weights/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(weights/'tokenizer.json'))

    def encode(text):
        ids = tok.encode(text, add_special_tokens=False).ids
        check(0 < len(ids) <= 1024 and tok.decode(ids, skip_special_tokens=False) == text, 'encoding')
        return ids

    check(encode(' Yes') == [155156] and encode(' No') == [150166], 'choice tokens')
    load_start = clock()
    reader = Model(weights)
    head = reader.d['lm_head.weight'][[155156, 150166]].float()
    initialized = clock()
    prior = parameters(reader)
    ready = clock()
    print('resident', prior, flush=True)

    def infer(ids):
        hidden = reader.hidden(ids)
        logits = reader.logits(hidden[-1:])[0]
        values = 30 * torch.tanh((head @ hidden[-1])/30)
        check(torch.isfinite(logits).all() and torch.isfinite(values).all(), 'output')
        return raw(hidden), raw(logits), float(values[0]-values[1])

    result = session(out, jobs, rows, encode, infer, answers)
    done = clock()
    post = parameters(reader)
    check(post == prior, 'model bytes changed')
    end = clock()
    write(out/'receipt.json', dict(result=result, phase=phase, before=prior, after=post,
          setup_ns=load_start-first, load_ns=initialized-load_start, before_ns=ready-initialized,
          after_ns=end-done, elapsed_ns=end-first, cpu_seconds=time.process_time(),
          peak_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
          events=sha(out/'events.jsonl'), replies=sha(out/'visible.json'),
          model=PIN, expert=sha('expert.so'), reader=sha('wide.py'), tokenizer=TOKENIZER,
          torch=torch.__version__, python=sys.version.split()[0]))


if __name__ == '__main__':
    execute(sys.argv[1])
