"""One private, offline llama.cpp CPU slot. Only a Unix socket in the run directory."""
import argparse
import ctypes
from hashlib import sha256
import http.client
import json
import math
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
import time

from common import clock, check, compact, inputs, instruction, log, sha, write

WEIGHTS = '52312daa5b2190c1f5723d33c3315c01c55af4206f6c6e6eb63f3d8dd52bb85e'
SERVER = '0cd57e0c5a5bcae0deb12504b47ee37ff2099459c2ad43a57098a62851bfcacc'


def request(path, url, obj=None):
    conn = http.client.HTTPConnection('localhost', timeout=60)
    try:
        conn.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        conn.sock.settimeout(60)
        conn.sock.connect(str(path))
        if obj is None:
            conn.request('GET', url)
        else:
            conn.request('POST', url, body=compact(obj), headers={'Content-Type': 'application/json'})
        reply = conn.getresponse()
        raw = reply.read(4 << 20)
        if obj is None and reply.status == 503:
            return None
        check(reply.status == 200, f'{reply.status}, {raw[:200]!r}')
        return json.loads(raw)
    finally:
        conn.close()


def snapshot(pid):
    root = Path(f'/proc/{pid}')
    for f in (root / 'fdinfo').glob('*'):
        try:
            check('drm-client-id' not in f.read_text(), 'unexpected device')
        except FileNotFoundError:
            continue
    return int(re.search(r'^VmHWM:\s+(\d+) kB', (root/'status').read_text(), re.M)[1])*1024


def main(args):
    start = clock()
    os.umask(0o077)
    rows = inputs(args.data, args.split)
    folder = args.output.resolve()
    folder.mkdir()
    path = folder/'helper.sock'
    check(len(str(path).encode()) < 104, 'socket path')
    runtime = Path(os.environ['RUNTIME'])
    model = Path(os.environ['QWEN'])
    program = runtime / 'llama-server'
    check(sha(program) == SERVER and sha(model) == WEIGHTS, 'peer pin')
    libs = {p.name: sha(p) for p in sorted(runtime.glob('*.so*')) if p.is_file() and not p.is_symlink()}
    boot = clock()
    cmd = ['--offline', '--no-ui', '-np', '1', '-c', '512', '-b', '256', '-ub', '256',
           '--device', 'none', '-ngl', '0', '--no-kv-offload', '--no-op-offload',
           '--no-context-shift', '--fit', 'off', '-cram', '0', '-t', '6', '-tb', '6', '--load-mode', 'none']
    env = dict(PATH=os.environ['PATH'], HOME=os.environ['HOME'], LD_LIBRARY_PATH=str(runtime),
               VK_DRIVER_FILES='/dev/null', VK_ICD_FILENAMES='/dev/null', CUDA_VISIBLE_DEVICES='',
               HIP_VISIBLE_DEVICES='', ROCR_VISIBLE_DEVICES='', OMP_NUM_THREADS='6')
    parent = os.getpid()

    def on_exit():
        if ctypes.CDLL(None).prctl(1, signal.SIGKILL, 0, 0, 0) or os.getppid() != parent:
            os._exit(87)

    with (folder/'private.log').open('xb') as f:
        child = subprocess.Popen([str(program), '-m', str(model), '--host', str(path)] + cmd,
                                 env=env, stdout=f, stderr=f, stdin=subprocess.DEVNULL, preexec_fn=on_exit)
    try:
        while True:
            check(child.poll() is None and clock()-boot < 300*10**9, 'startup')
            if path.is_socket():
                try:
                    if (request(path, '/health') or {}).get('status') == 'ok':
                        break
                except (ConnectionError, FileNotFoundError):
                    pass
            time.sleep(0.25)
        peak = snapshot(child.pid)
        check(peak > 18_000_000_000, 'expected model on host')
        tokens = []
        for text in (' No', ' Yes'):
            ids = request(path, '/tokenize', dict(content=text, add_special=False))['tokens']
            check(len(ids) == 1, 'ambiguous decision token')
            tokens.extend(ids)
        # Equal logit offsets surface the two tokens even if one is far outside top-k.
        # The common offset cancels in the conditional probability and in the argmax.
        bias = [[idx, 50.0] for idx in tokens]
        ready = clock()
        for i, row in enumerate(rows):
            first = clock()
            prompt = ('<|im_start|>user\n' + instruction(row) +
                      '<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\nAnswer:')
            query = dict(prompt=prompt, n_predict=1, seed=37, temperature=1.0, logit_bias=bias,
                         top_k=0, top_p=1.0, min_p=0.0, samplers=['temperature'], n_probs=2,
                         cache_prompt=False, post_sampling_probs=True, stream=False)
            sent = clock()
            result = request(path, '/completion', query)
            received = clock()
            probs = result['completion_probabilities'][0]['top_probs']
            if i == 0:
                print('first response', tokens, probs, result['timings'], flush=True)
            dist = {q['id']: q['prob'] for q in probs}
            check(set(dist) == set(tokens) and abs(sum(dist.values()) - 1) < 1e-5, 'choices')
            check(all(math.isfinite(p) and 0 <= p <= 1 for p in dist.values()), 'probabilities')
            check(not result['truncated'] and result['tokens_predicted'] == 1, 'incomplete request')
            yes = dist[tokens[1]] / sum(dist.values())
            end = clock()
            if args.split == 'practice':
                ref = request(path, '/completion', dict(query, logit_bias=[], n_probs=4096))
                raw = {q['id']: q['prob'] for q in ref['completion_probabilities'][0]['top_probs']}
                baseline = raw[tokens[1]] / (raw[tokens[0]] + raw[tokens[1]])
                print('unbiased difference', abs(yes-baseline), flush=True)
                check(abs(yes-baseline) < .00001, 'conditional probability difference')
            peak = max(peak, snapshot(child.pid))
            stats = result['timings']
            check(stats.get('cache_n', 0) == 0, 'cached request')
            log(folder/'calls.jsonl', dict(id=row['id'], yes=yes, vote=int(yes > 0.5),
                pair=[dist[i] for i in tokens],
                prompt_sha=sha256(prompt.encode()).hexdigest(), tokens=stats['prompt_n'],
                bytes=len(prompt.encode()), wall_ns=end-first, socket_ns=received-sent, timing=stats))
            if (i+1) % 10 == 0 or i+1 == len(rows):
                print('completed', i+1, round((end-ready)*1e-9, 3), flush=True)
        done = clock()
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(30)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        if path.is_socket():
            path.unlink()
    closed = clock()
    check(sha(model) == WEIGHTS, 'changed checkpoint')
    write(folder/'receipt.json', dict(source=sha(args.data), split=args.split, program=SERVER, libraries=libs,
          weights=WEIGHTS, model_bytes=model.stat().st_size, peak_bytes=peak, python=sys.version.split()[0],
          argv=cmd, tokens=tokens, calls=len(rows), digest=sha(folder/'calls.jsonl'),
          verify_ns=boot-start, setup_ns=ready-boot, serve_ns=done-ready, release_ns=closed-done,
          recheck_ns=clock()-closed, exit=child.returncode))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('split', choices=['practice', 'teach', 'test'])
    p.add_argument('data', type=Path)
    p.add_argument('output', type=Path)
    main(p.parse_args())
