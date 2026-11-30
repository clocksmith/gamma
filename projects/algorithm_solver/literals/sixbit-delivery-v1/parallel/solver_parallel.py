"""Parallel W2 rank and fixed-certificate replay on public Six-Bit corpora."""

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import chain
import multiprocessing
from pathlib import Path
import sys

LITERALS = Path(__file__).resolve().parents[2]
LADDER = LITERALS / 'capacity-ladder-v1'
sys.path[:0] = [str(LADDER), str(LITERALS / 'capacity-boundary-v1')]
import capped
import check_certificate as reference
import evaluate as boundary


def pool(workers, initializer=None, initargs=()):
    return ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context('spawn'),
                               initializer=initializer, initargs=initargs)


def local_support(programs):
    counts = Counter()
    for text in programs:
        counts.update({text[i:i + 2] for i in range(len(text) - 1)})
    return counts


def cut(args):
    programs, shared = args
    blocks = set()
    for text in programs:
        start = 0
        for i in range(len(text) - 1):
            if text[i:i + 2] not in shared:
                blocks.add(text[start:i + 1])
                start = i + 1
        blocks.add(text[start:])
    return blocks


def vector(word, columns, prime, base):
    row, weight = [0] * len(columns), 1
    for ch in word:
        i = columns[ch]
        row[i] = (row[i] + weight) % prime
        weight = weight * base % prime
    return row


def local_bases(args):
    words, columns = args
    return [reference.echelon((vector(w, columns, p, b) for w in words), p) for p, b in boundary.FIELDS]


def rank_with_pool(programs, workers, executor=None):
    run = map if executor is None else executor.map
    shards = [programs[i::workers] for i in range(min(workers, len(programs)))]
    counts = Counter()
    for local in run(local_support, shards):
        counts.update(local)
    shared = {pair for pair, docs in counts.items() if docs >= 2}
    blocks = sorted(set().union(*run(cut, [(shard, shared) for shard in shards])))
    columns = {ch: i for i, ch in enumerate(sorted(set(''.join(programs))))}
    parts = list(run(local_bases, [(blocks[i::workers], columns) for i in range(workers)]))
    # Every shard uses the same global columns. RREF uniquely names the row space.
    if len(parts) == 1:
        bases = parts[0]
    else:
        bases = [reference.echelon(chain.from_iterable(part[j] for part in parts), p)
                 for j, (p, _) in enumerate(boundary.FIELDS)]
    return counts, blocks, bases


def rank(programs, workers):
    if workers == 1:
        return rank_with_pool(programs, 1)
    with pool(workers) as executor:
        return rank_with_pool(programs, workers, executor)


def prepare_proof(programs, cert):
    """Validate global obligations once before distributing complete node obligations."""
    if (cert['schema'], cert['rule']) != ('bits-defect-tree/v1', 'W2'):
        raise ValueError('unexpected certificate schema or rule')
    p, b = cert['prime'], cert['base']
    if not reference.is_prime(p) or type(b) is not int or not 1 <= b < p:
        raise ValueError('invalid field or base')
    alphabet = sorted(set(''.join(programs)))
    if alphabet != cert['letters'] or type(cert['refutes']) is not int:
        raise ValueError('invalid alphabet or bound')
    columns = {ch: i for i, ch in enumerate(alphabet)}
    kernel = cert['kernel']
    reference._rows(kernel, len(alphabet), p, 'kernel')
    blocks = set(boundary.forced_blocks(programs))
    rank_bound = boundary.rank(blocks, p, b)
    if len(kernel) != len(columns) - rank_bound or len(reference.echelon(kernel, p)) != len(kernel):
        raise ValueError('invalid kernel dimension')
    for block in blocks:
        v = vector(block, columns, p, b)
        if any(sum(x*y for x, y in zip(z, v)) % p for z in kernel):
            raise ValueError('invalid kernel vector')
    nodes = cert['nodes']
    if not nodes or nodes[0]['space'] or nodes[0]['spare'] != cert['refutes'] - rank_bound:
        raise ValueError('invalid root')
    spaces = []
    for node in nodes:
        reference._rows(node['space'], len(kernel), p, 'space')
        children, spare, pos, block = node['children'], node['spare'], node['position'], node['block']
        if type(spare) is not int or spare < 0 or block not in blocks or type(pos) is not int or not 0 <= pos < len(block):
            raise ValueError('invalid spare or witness')
        if not isinstance(children, list) or any(type(n) is not int or not 0 <= n < len(nodes) for n in children):
            raise ValueError('invalid child index')
        if any(nodes[n]['spare'] != spare - 1 for n in children):
            raise ValueError('invalid child depth')
        spaces.append(reference.echelon(node['space'], p))
    whole = set(programs)
    eligible = {programs[n][i:j] for n, i, j in capped.Capped().occurrences(programs)}
    phi = {ch: tuple(z[i] for z in kernel) for ch, i in columns.items()}
    return nodes, spaces, eligible, whole, phi, p, b


def node_vectors(state, block, pos):
    nodes, spaces, eligible, whole, phi, p, base = state
    prefix = [[0] * len(phi[block[pos]])]
    weight = 1
    for ch in block:
        prefix.append([(x + weight * y) % p for x, y in zip(prefix[-1], phi[ch])])
        weight = weight * base % p
    vectors = set()
    # A <=160-byte entry also has at most 160 Python characters.
    for a in range(max(0, pos - capped.CAP + 1), pos + 1):
        for b in range(pos + 1, min(len(block), a + capped.CAP) + 1):
            if block[a:b] in eligible or (b - a == 1 and block[a] not in whole):
                vectors.add(tuple((x - y) % p for x, y in zip(prefix[b], prefix[a])))
    return vectors


def check_nodes(state, indices):
    nodes, spaces, eligible, whole, phi, p, base = state
    vectors_for = lru_cache(maxsize=None)(lambda block, pos: node_vectors(state, block, pos))
    for n in indices:
        node, space = nodes[n], spaces[n]
        children = {spaces[i] for i in node['children']}
        for vec in vectors_for(node['block'], node['position']):
            bigger = reference.echelon((*space, vec), p)
            if bigger == space or (node['spare'] > 0 and bigger not in children):
                raise ValueError(f'node {n} fails the witness or child-space obligation')
    return len(indices)


def init_proof_worker(state):
    global proof_state
    proof_state = state


def worker_nodes(indices):
    return check_nodes(proof_state, indices)


def replay(programs, cert, workers):
    state = prepare_proof(programs, cert)
    indices = range(len(cert['nodes']))
    if workers == 1:
        completed = check_nodes(state, indices)
    else:
        # Interleaving leaves avoids giving one worker the entire long branch.
        with pool(workers, init_proof_worker, (state,)) as executor:
            completed = sum(executor.map(worker_nodes, [indices[i::workers] for i in range(workers)]))
    if completed != len(indices):
        raise ValueError('incomplete node coverage')
    return cert['refutes'] + 1
