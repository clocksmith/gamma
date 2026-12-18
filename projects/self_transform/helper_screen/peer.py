"""One private, offline llama.cpp CPU slot per helper. Only a Unix socket in the run directory."""
import argparse
import ctypes
from hashlib import sha256
import http.client
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
import time

from common import clock, check, compact, inputs, instruction, log, sha, write

SERVER = '0cd57e0c5a5bcae0deb12504b47ee37ff2099459c2ad43a57098a62851bfcacc'


def request(path, url, obj=None, limit=60):
    conn = http.client.HTTPConnection('localhost', timeout=limit)
    try:
        conn.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        conn.sock.settimeout(limit)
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
    rows = inputs(args.data)
    folder = args.output.resolve()
    folder.mkdir()
    path = folder/'helper.sock'
    check(len(str(path).encode()) < 104, 'socket path')
    runtime = Path(os.environ['RUNTIME'])
    model = Path(os.environ['HELPER'])
    program = runtime / 'llama-server'
    weights = sha(model)
    check(sha(program) == SERVER and weights == args.pin, 'helper pin')
    libs = {p.name: sha(p) for p in sorted(runtime.glob('*.so*')) if p.is_file() and not p.is_symlink()}
    boot = clock()
    threads = str(args.threads)
    cmd = ['--offline', '--no-ui', '-np', '1', '-c', str(args.context), '-b', '256', '-ub', '256',
           '--device', 'none', '-ngl', '0', '--no-kv-offload', '--no-op-offload',
           '--no-context-shift', '--fit', 'off', '-cram', '0', '-t', threads, '-tb', threads,
           '--load-mode', 'none']
    env = dict(PATH=os.environ['PATH'], HOME=os.environ['HOME'], LD_LIBRARY_PATH=str(runtime),
               VK_DRIVER_FILES='/dev/null', VK_ICD_FILENAMES='/dev/null', CUDA_VISIBLE_DEVICES='',
               HIP_VISIBLE_DEVICES='', ROCR_VISIBLE_DEVICES='', OMP_NUM_THREADS=threads)
    parent = os.getpid()

    def on_exit():
        if ctypes.CDLL(None).prctl(1, signal.SIGKILL, 0, 0, 0) or os.getppid() != parent:
            os._exit(87)

    with (folder/'private.log').open('xb') as f:
        child = subprocess.Popen([str(program), '-m', str(model), '--host', str(path)] + cmd,
                                 env=env, stdout=f, stderr=f, stdin=subprocess.DEVNULL, preexec_fn=on_exit)
    try:
        while True:
            check(child.poll() is None and clock()-boot < 600*10**9, 'startup')
            if path.is_socket():
                try:
                    if (request(path, '/health') or {}).get('status') == 'ok':
                        break
                except (ConnectionError, FileNotFoundError):
                    pass
            time.sleep(0.25)
        peak = snapshot(child.pid)
        check(peak > 0.9 * model.stat().st_size, 'expected model on host')
        template = (request(path, '/props') or {}).get('chat_template', '')
        check('<|im_start|>' in template, 'unexpected chat template')
        closes_thought = '</think>' in template
        ready = clock()
        for i, row in enumerate(rows):
            first = clock()
            head = '<|im_start|>user\n' + instruction(row) + '<|im_end|>\n<|im_start|>assistant\n'
            thought, think = '', None
            if args.think:
                draft = request(path, '/completion', dict(
                    prompt=head + '<think>\n', n_predict=args.think, seed=37, temperature=0.0, top_k=1,
                    samplers=['top_k'], stop=['</think>'], cache_prompt=False, stream=False), limit=1800)
                thought = draft['content'].strip()
                think = dict(tokens=draft['tokens_predicted'], closed=bool(draft.get('stopping_word')),
                             truncated=draft['truncated'], timing=draft['timings'],
                             sha=sha256(thought.encode()).hexdigest())
                prompt = head + '<think>\n' + thought + '\n</think>\n\nAnswer:'
            else:
                prompt = head + '<think>\n\n</think>\n\nAnswer:'
            # Greedy decoding restricted to the listed options by a grammar.
            grammar = 'root ::= ' + ' | '.join(json.dumps(' ' + o) for o in row['options'])
            query = dict(prompt=prompt, n_predict=8, seed=37, temperature=0.0, top_k=1, samplers=['top_k'],
                         grammar=grammar, cache_prompt=bool(args.think), stream=False)
            sent = clock()
            result = request(path, '/completion', query, limit=1800)
            received = clock()
            answer = result['content'].strip()
            check(answer in row['options'] and not result['truncated'], 'answer outside the options ' + row['id'])
            end = clock()
            if i == 0:
                print('first response', repr(result['content']), result['timings'], flush=True)
            peak = max(peak, snapshot(child.pid))
            log(folder/'calls.jsonl', dict(
                id=row['id'], choice=row['options'].index(answer),
                prompt_sha=sha256(prompt.encode()).hexdigest(), tokens=result['timings']['prompt_n'],
                bytes=len(prompt.encode()), wall_ns=end-first, socket_ns=received-sent,
                timing=result['timings'], think=think))
            if args.keep and thought:
                log(folder/'thoughts.jsonl', dict(id=row['id'], thought=thought))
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
    write(folder/'receipt.json', dict(
        source=sha(args.data), program=SERVER, libraries=libs, weights=weights,
        model_bytes=model.stat().st_size, peak_bytes=peak, python=sys.version.split()[0], argv=cmd,
        think=args.think, template_sha=sha256(template.encode()).hexdigest(),
        template_closes_thought=closes_thought, calls=len(rows), digest=sha(folder/'calls.jsonl'),
        verify_ns=boot-start, setup_ns=ready-boot, serve_ns=done-ready, release_ns=closed-done,
        exit=child.returncode))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('data', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--pin', required=True, help='sha256 of the helper weights')
    p.add_argument('--threads', type=int, default=6)
    p.add_argument('--context', type=int, default=512)
    p.add_argument('--think', type=int, default=0, help='thinking token budget before the answer; 0 answers directly')
    p.add_argument('--keep', action='store_true', help='keep the private thought text beside the calls')
    main(p.parse_args())
