"""Build native CPU and Metal counters. Verify every run against W2 document support."""

import argparse
from array import array
from hashlib import sha256
import json
from pathlib import Path
import platform
from statistics import median
import subprocess
import sys
import tempfile
import time

import solver_parallel as s
import real_corpora

HERE = Path(__file__).resolve().parent


def clock_ms():
    return time.perf_counter_ns() / 1_000_000


def encode(programs, path):
    columns = {ch: i for i, ch in enumerate(sorted(set(''.join(programs))))}
    offsets = [0]
    for p in programs:
        offsets.append(offsets[-1]+len(p))
    words = array('I', [len(programs), len(columns), offsets[-1], *offsets])
    words.extend(columns[ch] for p in programs for ch in p)
    if sys.byteorder != 'little' or words.itemsize != 4:
        raise RuntimeError('this Apple Silicon benchmark uses little-endian 32-bit symbols')
    path.write_bytes(words.tobytes())
    return columns


def verify(programs, columns):
    expected = array('I', [0]) * (len(columns)**2)
    for (a, b), owners in s.boundary.window_owners(programs).items():
        expected[columns[a]*len(columns)+columns[b]] = len(owners)
    return expected.tobytes()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', type=Path, default=HERE / 'metal-results.json')
    args = cli.parse_args()
    programs = real_corpora.corpora()['public/P04']
    with tempfile.TemporaryDirectory(prefix='sixbit-metal-') as tmp:
        tmp = Path(tmp)
        source = HERE / 'support.mm'
        compile_ms, rows = {}, {'cpu': [], 'metal': []}
        template = ['clang++', '-std=c++17', '-O3', '-DNDEBUG']
        options = {'cpu': ['-x', 'c++', '-DCPU_ONLY'],
                   'metal': ['-fobjc-arc', '-framework', 'Metal', '-framework', 'Foundation']}
        for mode, flags in options.items():
            t = clock_ms()
            subprocess.run([*template, *flags, str(source), '-o', str(tmp/mode)], check=True)
            compile_ms[mode] = clock_ms() - t
        infile = tmp/'corpus.bin'
        columns = encode(programs, infile)
        expected = verify(programs, columns)
        # Five one-query processes and three multi-query processes per backend.
        for idx, repetitions in enumerate([1, 1, 1, 1, 1, 51, 51, 51]):
            for mode in (['cpu', 'metal'] if idx % 2 == 0 else ['metal', 'cpu']):
                start = clock_ms()
                encode(programs, infile)
                encoded = clock_ms()
                dest = tmp/f'{mode}.out'
                raw = subprocess.check_output([str(tmp/mode), str(infile), str(dest), str(repetitions)])
                elapsed = clock_ms() - start
                if dest.read_bytes() != expected:
                    raise ValueError(f'{mode} disagrees with reference support')
                rows[mode].append(dict(json.loads(raw), repetitions=repetitions,
                                       encode_ms=encoded-start, launch_through_output_with_encode_ms=elapsed))
        summary = {}
        for mode, samples in rows.items():
            cold, warm = samples[:5], samples[5:]
            summary[mode] = {
                'one_query_process_wall_with_encode_ms': median(s['launch_through_output_with_encode_ms'] for s in cold),
                'one_query_internal_setup_ms': median(s['setup_ms'] for s in cold),
                'warm_job_ms': median(s['warm_job_median_ms'] for s in warm),
                'compile_ms': compile_ms[mode],
            }
        result = {'schema': 1, 'platform': platform.platform(), 'compiler': subprocess.check_output(
            ['clang++', '--version'], text=True).splitlines()[0], 'case': 'public/P04', 'documents': len(programs),
            'chars': sum(map(len, programs)), 'alphabet': len(columns), 'total_pairs': len(expected)//4,
            'exact_support_sha256': sha256(expected).hexdigest(),
            'source_sha256': {path.name: sha256(path.read_bytes()).hexdigest()
                              for path in [source, Path(__file__), s.LITERALS/'capacity-lagrangian-race-v1/public-instances.json']},
            'summary': summary, 'samples': rows,
            'timing': 'cold process wall from original in-memory programs through symbol encoding, program launch, all backend setup, physical dispatch / CPU counting, readback and file output; hash verification is outside both timers. Warm per-job excludes resident setup and file IO, includes all per-query buffer allocations, copies, GPU wait and host popcount.'}
        args.output.write_text(json.dumps(result, sort_keys=True, indent=2)+'\n')
        print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
