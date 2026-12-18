"""Run unmodified Inkling on CPU, branch the final block, and fit binary readouts."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np
from tokenizers import Tokenizer
import torch

from common import check, clock, inputs, instruction, log, sha, write
from cpu import Model, PIN, guard, mix, rms

TOKENIZER = 'b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'
WIDTH = 2304
SPLIT = 96


def encode(tokenizer, row):
    sys_msg = '<|message_system|><|content_text|>Thinking effort level: 0<|end_message|>'
    user = '<|message_user|><|content_text|>' + instruction(row) + '<|end_message|>'
    reply = '<|message_model|><|content_text|>Answer:'
    prompt = sys_msg + user + reply
    ids = tokenizer.encode(prompt, add_special_tokens=False).ids
    check(0 < len(ids) <= 128 and tokenizer.decode(ids, skip_special_tokens=False) == prompt,
          'prompt encoding')
    return ids, sha256(prompt.encode()).hexdigest()


class Reader(Model):
    def block(self, i, h, states, msg):
        h = super().block(i, h, states, msg)
        if i == 17:
            # Tuple of references. Every pass starts with the same embedding and stem.
            check(len(states) == 3, 'unexpected depth')
            self.taps.append((*states, h))
        return h

    def run(self, tokens):
        self.taps = []
        hidden = self.hidden(tokens)
        check(len(self.taps) == 3, 'pass count')
        check(all(x[0] is self.taps[0][0] and x[1] is self.taps[0][1] for x in self.taps),
              'shared prefix')
        return hidden

    def coda(self, tap, delta=None):
        # Six full-sequence layers, with new depth bookkeeping and no cross-loop input.
        emb, stem, left, h = tap
        if delta is not None:
            left = left + delta[0]
            h = h + delta[1]
        states = [emb, stem, left]
        for k in range(18, 24):
            h = super().block(k, h, states, None)
        return rms(mix(states + [h], self.d['model.final_input.query'])[0]) * self.d['model.norm.weight']


def fit_teacher(x, y):
    # One 2,304-coordinate affine readout per pass, targeting the final Yes - No gap.
    check(x.ndim == 3 and x.shape[1:] == (3, WIDTH) and len(y) == len(x), 'readout shape')
    result = []
    for rows in x.transpose(1, 0, 2):
        mean = rows.mean(axis=0)
        features = rows - mean
        dual = np.linalg.solve(features @ features.T + .1*np.eye(len(rows)), y - y.mean())
        w = features.T @ dual
        result.append(np.r_[w, y.mean() - mean @ w])
    return np.array(result)


def translated(taps):
    # Equal prompt weight. Estimate the shift between corresponding block sums over all tokens.
    return np.stack([np.stack([(taps[2][k] - taps[p][k]).double().mean(0).numpy()
                               for k in (2, 3)]) for p in (0, 1)])


def features(taps):
    x = torch.stack([v[-1][-1] for v in taps]).double().numpy()
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def apply_readout(weights, x):
    return ((weights[:, :-1]*x).sum(axis=1) + weights[:, -1]).tolist()


def load_fit(folder):
    weights = np.load(folder/'readout.npy', allow_pickle=False)
    delta = torch.from_numpy(np.load(folder/'translation.npy', allow_pickle=False))
    check(weights.shape == (3, WIDTH+1) and delta.shape == (2, 2, WIDTH), 'bad readout')
    return weights, delta


def save_fit(folder, xs, ys, shifts):
    weights = fit_teacher(np.stack(xs), np.array(ys))
    delta = np.mean(shifts, axis=0).astype(np.float32)
    check(np.isfinite(weights).all() and np.isfinite(delta).all(), 'invalid fits')
    np.save(folder/'readout.npy', weights, allow_pickle=False)
    np.save(folder/'translation.npy', delta, allow_pickle=False)
    return load_fit(folder)


def fit_pins(folder):
    return {name: sha(folder/name) for name in ('readout.npy', 'translation.npy')}


@torch.inference_mode()
def execute(args):
    start = clock()
    guard(60)
    check(__debug__ and torch.get_num_threads() == 6, 'worker configuration')
    model_dir = Path(os.environ['MODEL'])
    out = args.output
    out.mkdir(mode=0o700)
    rows = inputs(args.data, args.split)
    check(sha(model_dir/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(model_dir/'tokenizer.json'))
    for text, token in [(' Yes', 155156), (' No', 150166)]:
        check(tok.encode(text, add_special_tokens=False).ids == [token], 'vote token')
    for r in rows:
        encode(tok, r)
    fit = args.fit if args.split == 'test' else out
    if args.split == 'test':
        check(fit and args.freeze and fit_pins(fit) == args.freeze, 'unfrozen reader')
        weights, delta = load_fit(fit)
    t0 = clock()
    reader = Reader(model_dir)
    head = reader.d['lm_head.weight'][[155156, 150166]].float()
    norm = reader.d['model.norm.weight']
    ready = clock()
    print('Inkling loaded', PIN, len(rows), 'inputs', flush=True)

    def gap(x):
        logits = 30 * torch.tanh((head @ x[-1]) / 30)
        check(torch.isfinite(logits).all(), 'nonfinite output')
        return float(logits[0] - logits[1])

    n = 0 if args.split == 'test' else 2 if args.split == 'practice' else SPLIT
    xs, ys, shifts = [], [], []
    fit_ns = setup_ns = 0
    # Alternate which branched path runs first. The original answer is always computed first.
    parity = []
    for i, row in enumerate(rows):
        begin = clock()
        ids, digest = encode(tok, row)
        encoded = clock()
        h = reader.run(ids)
        final_gap = gap(h)
        local_done = clock()
        raw = [gap(rms(tap[3][-1:])*norm) for tap in reader.taps]
        after_raw = clock()
        elapsed = dict(render=encoded-begin, original=local_done-encoded, B=after_raw-local_done)
        data = dict(id=row['id'], tokens=len(ids), prompt_sha=digest, gap=final_gap, B=raw,
                    retained_bytes=4 * WIDTH * len(ids) * 4, ns=elapsed)
        if i < n:
            xs.append(features(reader.taps))
            ys.append(final_gap)
            shifts.append(translated(reader.taps))
            setup_ns += clock()-after_raw
            if i+1 == n:
                fit_start = clock()
                weights, delta = save_fit(out, xs, ys, shifts)
                fit_ns = clock()-fit_start
                del xs, ys, shifts
        else:
            timer = clock()
            data['C'] = apply_readout(weights, features(reader.taps))
            elapsed['C'] = clock()-timer
        for arm in ('DE' if i % 2 == 0 else 'ED'):
            if arm == 'E' and i < n:
                continue
            times, gaps = [], []
            for p in (0, 1):
                timer = clock()
                adjustment = None if arm == 'D' else delta[p]
                gaps.append(gap(reader.coda(reader.taps[p], adjustment)))
                times.append(clock()-timer)
            data[arm] = [*gaps, final_gap]
            elapsed[arm] = times
        if i in (0, len(rows)-1, n):
            # Final-block equivalence and isolation of current and later local answers.
            check(torch.equal(reader.coda(reader.taps[2]), h), 'final pass parity')
            check(torch.equal(reader.hidden(ids), h), 'unchanged local computation')
            plain = Model.hidden
            original_block = reader.block
            try:
                reader.block = Model.block.__get__(reader, Model)
                check(torch.equal(plain(reader, ids), h), 'original worker mismatch')
            finally:
                reader.block = original_block
            parity.append(i)
        reader.taps = []
        data['ns']['worker'] = clock()-begin
        data['peak_bytes'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        log(out/'local.jsonl', data)
        if i % 5 == 0 or i+1 == len(rows):
            print('completed', i+1, len(rows), 'seconds', round((clock()-ready)/1e9, 2),
                  'last_tokens', len(ids), flush=True)
    end = clock()
    write(out/'receipt.json', dict(model=PIN, tokenizer=TOKENIZER, python=sys.version.split()[0],
          torch=torch.__version__, numpy=np.__version__, count=len(rows), split=args.split,
          data=sha(args.data), choices=sha(out/'local.jsonl'), fit=fit_pins(fit), parity=parity,
          setup_ns=t0-start, load_ns=ready-t0, phase_features_ns=setup_ns, train_ns=fit_ns,
          elapsed_ns=end-start, peak_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
          cpu_seconds=time.process_time(), expert=sha('expert.so')))


if __name__ == '__main__':
    import json
    p = argparse.ArgumentParser()
    p.add_argument('split', choices=['practice', 'teach', 'test'])
    p.add_argument('data', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--fit', type=Path)
    p.add_argument('--freeze', type=json.loads)
    execute(p.parse_args())
