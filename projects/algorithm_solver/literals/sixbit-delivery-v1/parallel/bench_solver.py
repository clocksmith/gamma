"""Time one real global rank and one full single-certificate replay."""

import argparse
import copy
from hashlib import sha256
import json
import os
import platform
from pathlib import Path
from statistics import median
import subprocess
import time

import solver_parallel as s
import real_corpora

HERE = Path(__file__).resolve().parent


def measured(fn, *args):
    t = time.perf_counter()
    result = fn(*args)
    return result, time.perf_counter() - t


def fingerprint(obj):
    data = json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode()
    return sha256(data).hexdigest()


def machine():
    return {'machine': platform.machine(), 'system': platform.platform(),
            'python': platform.python_version(), 'logical_cpus': os.cpu_count(),
            'load_average': list(os.getloadavg()),
            'cpu': subprocess.check_output(['sysctl', '-n', 'machdep.cpu.brand_string'], text=True).strip()}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--repeats', type=int, default=3)
    cli.add_argument('--output', type=Path, default=HERE / 'solver-results.json')
    args = cli.parse_args()
    cases = real_corpora.corpora()
    programs = cases['public/P04']
    proof_programs = cases['race/B04']
    cert_file = s.LADDER / 'certificates/race-B04.json'
    cert = json.loads(cert_file.read_bytes())
    rank_input = s.LITERALS / 'capacity-lagrangian-race-v1/public-instances.json'
    proof_input = s.LITERALS / 'capacity-race-v1/boundary-instances.json'
    support = {pair: len(owners) for pair, owners in s.boundary.window_owners(programs).items()}
    blocks = sorted(set(s.boundary.forced_blocks(programs)))
    ranks, ref_time = measured(lambda: [s.boundary.rank(blocks, p, b) for p, b in s.boundary.FIELDS])
    upstream_r, upstream_rank_time = measured(s.boundary.block_rank, programs)
    if upstream_r != max(ranks):
        raise ValueError('upstream rank mismatch')
    bound, upstream_time = measured(s.reference.check, proof_programs, cert)
    # A deficient case exercises the contents of nontrivial RREFs as well as their ranks.
    check_blocks = sorted(set(s.boundary.forced_blocks(proof_programs)))
    columns = {c: i for i, c in enumerate(sorted(set(''.join(proof_programs))))}
    expected_bases = [s.reference.echelon((s.vector(w, columns, p, b) for w in check_blocks), p)
                      for p, b in s.boundary.FIELDS]
    certified_field = s.boundary.FIELDS.index((cert['prime'], cert['base']))
    for row in expected_bases[certified_field]:
        if any(sum(a*b for a, b in zip(z, row)) % cert['prime'] for z in cert['kernel']):
            raise ValueError('direct basis disagrees with certified kernel')
    if len(expected_bases[certified_field]) + len(cert['kernel']) != len(columns):
        raise ValueError('certified rank and kernel dimensions differ')
    for n in (1, 2, 4, 8):
        if s.rank(proof_programs, n)[2] != expected_bases:
            raise ValueError(f'rank-deficient basis disagreed for {n} workers')
    canonical = None
    # Each pass rotates worker order to limit thermal and carryover bias.
    timings = {mode: {i: [] for i in (1, 2, 4, 8)} for mode in ('rank', 'proof')}
    for rep in range(args.repeats):
        workers = [1, 2, 4, 8]
        workers = workers[rep % 4:] + workers[:rep % 4]
        for n in workers:
            (counts, shards, bases), sec = measured(s.rank, programs, n)
            if counts != support or shards != blocks or [len(b) for b in bases] != ranks:
                raise ValueError(f'{n} workers disagreed with upstream W2 support, cuts, or rank')
            if canonical is None:
                canonical = bases
            if bases != canonical:
                raise ValueError(f'{n} workers produced different reduced bases')
            timings['rank'][n].append(sec)
            result, sec = measured(s.replay, proof_programs, cert, n)
            if bound != result:
                raise ValueError(f'{n} workers disagreed with independently verified bound')
            timings['proof'][n].append(sec)
            print(rep, n, timings['rank'][n][-1], timings['proof'][n][-1], flush=True)
    # Corrupt valid shapes, including a witness assigned to a non-root worker.
    bad_child = copy.deepcopy(cert)
    bad_child['nodes'][0]['children'].clear()
    bad_leaf = copy.deepcopy(cert)
    # Moving a leaf to an ordinary occurrence in a forced block violates its witness.
    blocks_for_proof = sorted(set(s.boundary.forced_blocks(proof_programs)))
    letter = next(ch for ch in cert['letters'] if all(z[cert['letters'].index(ch)] == 0 for z in cert['kernel']))
    block = next(b for b in blocks_for_proof if letter in b)
    bad_leaf['nodes'][-1].update(block=block, position=block.index(letter))
    rejected = {}
    for name, damaged in [('missing_root_child', bad_child), ('bad_leaf_witness', bad_leaf)]:
        rejected[name] = []
        for label, verify in [('upstream', lambda: s.reference.check(proof_programs, damaged)),
                              ('parallel_4', lambda: s.replay(proof_programs, damaged, 4))]:
            try:
                verify()
            except ValueError as err:
                expected_node = 0 if name == 'missing_root_child' else len(cert['nodes'])-1
                if not str(err).startswith(f'node {expected_node}'):
                    raise ValueError(f'{label} rejected an unexpected node') from err
                rejected[name].append([label, expected_node])
            else:
                raise ValueError(f'{label} accepted {name}')
    result = {'schema': 1, 'environment': machine(), 'source_sha256': {
        file.name: sha256(file.read_bytes()).hexdigest() for file in
        [rank_input, proof_input, cert_file, Path(s.__file__), Path(__file__),
         Path(s.reference.__file__), Path(s.boundary.__file__), Path(s.capped.__file__)]},
        'timing': 'wall seconds from in-memory programs through result, including spawn/join and serial preflight; no resident pool',
        'rank': {'case': 'public/P04', 'docs': len(programs), 'chars': sum(map(len, programs)),
                 'alphabet': len(set(''.join(programs))), 'exact_support_pairs': len(support),
                 'shared_pairs': sum(x >= 2 for x in support.values()),
                 'unique_forced_blocks': len(blocks), 'fields': s.boundary.FIELDS, 'ranks': ranks,
                 'rref_sha256': fingerprint(canonical), 'upstream_rank_only_seconds': ref_time,
                 'upstream_full_rank_seconds': upstream_rank_time},
        'rank_deficient_check': {'case': 'race/B04', 'alphabet': len(columns), 'ranks': [len(b) for b in expected_bases],
                                 'rref_sha256': fingerprint(expected_bases), 'verified_workers': [1, 2, 4, 8],
                                 'kernel_dimension': len(cert['kernel'])},
        'proof': {'case': 'race/B04', 'certificate': cert_file.name, 'nodes': len(cert['nodes']),
                  'bound': bound, 'upstream_full_seconds': upstream_time, 'rejections': rejected},
        'seconds': timings,
        'median_seconds': {mode: {n: median(ts) for n, ts in by_n.items()} for mode, by_n in timings.items()}}
    args.output.write_text(json.dumps(result, sort_keys=True, indent=2)+'\n')


if __name__ == '__main__':
    main()
