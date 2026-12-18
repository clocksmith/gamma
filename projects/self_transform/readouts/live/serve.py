"""Cold start on a CPU. Keep one Inkling and one offline Qwen loaded for nine batches."""
from contextlib import contextmanager
import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import numpy as np
from tokenizers import Tokenizer
import torch

from common import clock, check, compact, inputs, instruction, log, sha, write
from cpu import Model, PIN, guard
from inkling import Reader, TOKENIZER, WIDTH, encode, apply_readout, features
from peer import SERVER, WEIGHTS, request, snapshot
from route import run_round, schedule


# Match the offline helper slot, including its 512-token window and empty prompt cache.
FLAGS = ['--offline', '--no-ui', '-np', '1', '-c', '512', '-b', '256', '-ub', '256',
         '--device', 'none', '-ngl', '0', '--no-kv-offload', '--no-op-offload',
         '--no-context-shift', '--fit', 'off', '-cram', '0', '-t', '6', '-tb', '6',
         '--load-mode', 'none']


def memory(pid):
    def current(process):
        line = next(s for s in Path(f'/proc/{process}/status').read_text().splitlines()
                    if s.startswith('VmRSS:'))
        return int(line.split()[1]) * 1024
    return dict(local=current(os.getpid()), peer=current(pid),
                local_hwm=snapshot(os.getpid()), peer_hwm=snapshot(pid))


@contextmanager
def offline_peer(folder, weights, stats):
    start = clock()
    runtime = Path(os.environ['RUNTIME'])
    binary = runtime/'llama-server'
    check(sha(binary) == SERVER and sha(weights) == WEIGHTS, 'peer checkpoint')
    stats.update(program=SERVER, weights=WEIGHTS, argv=FLAGS,
                 libraries={p.name: sha(p) for p in sorted(runtime.glob('*.so*'))
                            if p.is_file() and not p.is_symlink()})
    boot = clock()
    sock = folder/'helper.sock'
    check(len(str(sock).encode()) < 104, 'socket length')
    parent = os.getpid()

    def stop_with_parent():
        if ctypes.CDLL(None).prctl(1, signal.SIGKILL, 0, 0, 0) or os.getppid() != parent:
            os._exit(87)

    env = dict(PATH=os.environ['PATH'], HOME=os.environ['HOME'], LD_LIBRARY_PATH=str(runtime),
               VK_DRIVER_FILES='/dev/null', VK_ICD_FILENAMES='/dev/null', CUDA_VISIBLE_DEVICES='',
               HIP_VISIBLE_DEVICES='', ROCR_VISIBLE_DEVICES='', OMP_NUM_THREADS='6')
    with (folder/'private.log').open('xb') as f:
        child = subprocess.Popen([str(binary), '-m', str(weights), '--host', str(sock)] + FLAGS,
                                 env=env, stdout=f, stderr=f, stdin=subprocess.DEVNULL,
                                 preexec_fn=stop_with_parent)
    try:
        while True:
            check(child.poll() is None and clock()-boot < 300*10**9, 'helper startup')
            try:
                if sock.is_socket() and (request(sock, '/health') or {}).get('status') == 'ok':
                    break
            except (ConnectionError, FileNotFoundError):
                pass
            time.sleep(.25)
        check(snapshot(child.pid) > 18_000_000_000, 'expected CPU residency')
        ids = [request(sock, '/tokenize', dict(content=s, add_special=False))['tokens']
               for s in (' No', ' Yes')]
        check(len(ids[0]) == len(ids[1]) == 1 and ids[0] != ids[1], 'decision tokens')
        tokens = ids[0] + ids[1]
        stats.update(tokens=tokens, peer_verify_ns=boot-start, peer_load_ns=clock()-boot)
        yield child.pid, lambda r: call(sock, tokens, r)
    finally:
        shutdown = clock()
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(30)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        if sock.is_socket():
            sock.unlink()
        stats.update(peer_exit=child.returncode, peer_close_ns=clock()-shutdown)


def call(sock, tokens, row):
    prompt = ('<|im_start|>user\n' + instruction(row) +
              '<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\nAnswer:')
    query = dict(prompt=prompt, n_predict=1, seed=37, temperature=1.0,
                 logit_bias=[[idx, 50.] for idx in tokens], top_k=0, top_p=1.0, min_p=0.,
                 samplers=['temperature'], n_probs=2, cache_prompt=False, post_sampling_probs=True,
                 stream=False)
    t = clock()
    result = request(sock, '/completion', query)
    wall = clock()-t
    dist = {q['id']: q['prob'] for q in result['completion_probabilities'][0]['top_probs']}
    check(set(dist) == set(tokens) and abs(sum(dist.values())-1.) < .00001, 'choice set')
    check(not result['truncated'] and result['tokens_predicted'] == 1, 'incomplete completion')
    stats = result['timings']
    check(stats.get('cache_n', 0) == 0 and stats['prompt_n'] > 0, 'unmatched context')
    yes = dist[tokens[1]]/sum(dist.values())
    return dict(id=row['id'], pair=[dist[i] for i in tokens], yes=yes, vote=int(yes > .5),
                tokens=stats['prompt_n'], prompt_sha=sha256(prompt.encode()).hexdigest(),
                bytes=len(prompt.encode()), socket_ns=wall, timing=stats)


class Resident(Reader):
    capture = False

    def block(self, i, h, states, msg):
        if self.capture:
            return super().block(i, h, states, msg)
        return Model.block(self, i, h, states, msg)


def make_local(weights):
    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    for s, idx in [(' Yes', 155156), (' No', 150166)]:
        check(tok.encode(s, add_special_tokens=False).ids == [idx], 'local tokens')
    reader = Resident(root)
    head = reader.d['lm_head.weight'][[155156, 150166]].float()

    def infer(row, use_c):
        t = clock()
        ids, prompt = encode(tok, row)
        elapsed = clock()-t
        reader.capture = use_c
        h = reader.run(ids) if use_c else reader.hidden(ids)
        logits = 30 * torch.tanh((head @ h[-1]) / 30)
        check(torch.isfinite(logits).all(), 'local answer')
        data = dict(gap=float(logits[0]-logits[1]), tokens=len(ids), prompt_sha=prompt,
                    render_ns=elapsed, read_ns=0)
        if use_c:
            start = clock()
            data['C'] = apply_readout(weights, features(reader.taps))
            reader.taps = []
            data['read_ns'] = clock()-start
        return data
    return infer


@torch.inference_mode()
def execute():
    begin = clock()
    guard(82)
    check(__debug__ and torch.get_num_threads() == 6, 'configuration')
    os.umask(0o077)
    out = Path('served').resolve()
    out.mkdir()
    data = inputs('test.jsonl', 'test')
    check(sha('test.jsonl') == json.loads(Path('CASES.json').read_text())['test.jsonl'], 'test input')
    check(sha('readout.npy') == json.loads(Path('lenses.json').read_text())['readout.npy'], 'C')
    model = json.loads(Path('model.json').read_text())
    weights = np.load('readout.npy', allow_pickle=False)
    check(weights.shape == (3, WIDTH+1) and np.isfinite(weights).all(), 'C weights')
    stats = dict(model=PIN, tokenizer=TOKENIZER, expert=sha('expert.so'), torch=torch.__version__,
                 numpy=np.__version__, python=sys.version.split()[0], policy=sha('model.json'),
                 readout=sha('readout.npy'), data=sha('test.jsonl'), readout_bytes=weights.nbytes)
    # Only the explicitly staged fictional inputs in the fixed pilot subset can leave this process.
    allowed = {r['id']: r for r in data[:60]}

    def permit(row):
        return allowed.get(row['id']) == row

    def record(kind, payload):
        with (out/'log.jsonl').open('a') as f:
            f.write(compact(dict(batch=j, event=kind, payload=payload)))
            f.flush()
            os.fsync(f.fileno())

    qwen = Path(os.environ['QWEN'])
    with offline_peer(out, qwen, stats) as (pid, ask):
        load = clock()
        infer = make_local(weights)
        ready = clock()
        stats.update(load_ns=ready-load, startup_ns=ready-begin, before=memory(pid))
        print('resident', stats['before'], flush=True)
        for j, (i, arm) in enumerate(schedule()):
            batch = run_round(arm, data[i*20:(i+1)*20], model, infer, permit, ask, record)
            log(out/'batches.jsonl', dict(**batch, arm=arm, index=i, memory=memory(pid)))
            print('batch', j+1, i, arm, 'calls', sum(r['attempted'] for r in batch['rows']),
                  'seconds', round(batch['batch_ns']/1e9, 3), flush=True)
        stats.update(service_ns=clock()-ready)
        release = clock()
        del infer
        stats.update(release_ns=clock()-release)
    verify = clock()
    check(sha(qwen) == WEIGHTS, 'checkpoint changed')
    stats.update(peer_recheck_ns=clock()-verify, elapsed_ns=clock()-begin,
                 actions=sha(out/'log.jsonl'), batches=sha(out/'batches.jsonl'))
    write(out/'receipt.json', stats)


if __name__ == '__main__':
    execute()
