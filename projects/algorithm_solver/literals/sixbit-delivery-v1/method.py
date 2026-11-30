"""Byte-preserving fixed-work Six-Bit application experiment. API documented in METHOD.md."""
from __future__ import annotations

import ctypes as ct
import re
import subprocess
import tempfile
import time
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
# No merge crosses a file or lexical run. The exact parser can reuse entries anywhere.
RUNS = re.compile(rb'[A-Za-z_$]+|[0-9]+|[ \t]+|\r\n|[\r\n]|[^A-Za-z_$0-9 \t\r\n]+')
BYTE = tuple(bytes((i,)) for i in range(256))
PRIME = 1_000_000_007


@dataclass(frozen=True)
class Vocabulary:
    entries: tuple[bytes, ...]
    merges: tuple[tuple[bytes, bytes], ...]


@dataclass(frozen=True)
class Plan:
    ids: tuple[int, ...]
    native: bool = False
    priority: tuple[int, ...] = ()
    objective: str = 'tokens'
    metrics: dict = field(default_factory=dict, compare=False, hash=False)


def apply_pair(word, pair):
    left, right = pair
    merged = left + right
    result = []
    i = 0
    while i < len(word):
        if i + 1 < len(word) and word[i] == left and word[i+1] == right:
            result.append(merged)
            i += 2
        else:
            result.append(word[i])
            i += 1
    return tuple(result)


def train(files):
    """Train on every input. At most 255 material entries plus reserved ESC."""
    runs = Counter(run for doc in files for run in RUNS.findall(doc))
    counts = Counter()
    for run, weight in runs.items():
        for b, k in Counter(run).items():
            counts[b] += weight * k
    singletons = [BYTE[b] for b in sorted(counts, key=lambda b: (-counts[b], b))]
    # Keep room for merges even at the 64-slot operating point; ultimately include
    # each observed literal when it fits. ESC preserves every other byte.
    entries = singletons[:48]
    extra = iter(singletons[48:])
    words = {tuple(BYTE[b] for b in run): count for run, count in runs.items()}
    merges = []
    while len(entries) < 255:
        pairs = Counter()
        for word, weight in words.items():
            for pair in zip(word, word[1:]):
                if len(pair[0]) + len(pair[1]) <= 160:
                    pairs[pair] += weight
        # Max-frequency, then lexical tie break. Alternate material spelling can
        # introduce a token already present; keep its merge rule but never its ID twice.
        if not pairs:
            entries.extend(list(extra)[:255-len(entries)])
            break
        pair = min(pairs, key=lambda k: (-pairs[k], k))
        if pairs[pair] < 2:
            entries.extend(list(extra)[:255-len(entries)])
            break
        merges.append(pair)
        if b''.join(pair) not in entries:
            entries.append(b''.join(pair))
        changed = Counter()
        for word, weight in words.items():
            result = apply_pair(word, pair) if pair[0] in word else word
            changed[result] += weight
        words = changed
        if len(merges) % 2 == 0 and len(entries) < 255:
            value = next(extra, None)
            if value is not None:
                entries.append(value)
    return Vocabulary(tuple(entries), tuple(merges))


_scratch = None


@lru_cache(maxsize=1)
def engine():
    global _scratch
    _scratch = tempfile.TemporaryDirectory(prefix='sixbit-parse-')
    lib = str(Path(_scratch.name, 'parse.so'))
    subprocess.run(['cc', '-std=c99', '-O3', '-shared', '-fPIC', str(HERE/'parse.c'), '-o', lib], check=True)
    parse = ct.CDLL(lib).parse
    ip = ct.POINTER(ct.c_int)
    parse.argtypes = [ct.c_char_p, ct.c_int, ip, ip, ip, ct.c_int, ct.c_int, ip, ip, ip]
    parse.restype = ct.c_int
    return parse


@lru_cache(maxsize=48)
def trie(vocab, ids):
    edges = [{}]
    ends = [-1]
    for g in ids:
        node = 0
        for b in vocab.entries[g]:
            if b not in edges[node]:
                edges[node][b] = len(edges)
                edges.append({})
                ends.append(-1)
            node = edges[node][b]
        ends[node] = g
    table = (ct.c_int * (len(edges)*256))()
    for node, children in enumerate(edges):
        for b, child in children.items():
            table[256*node+b] = child
    return table, (ct.c_int * len(ends))(*ends)


def run_dp(files, vocab, plan, emit=False):
    parse = engine()
    edges, ends = trie(vocab, plan.ids)
    order = plan.priority or tuple(range(len(vocab.entries)))
    penalty = (ct.c_int * len(order))(*order)
    counts = (ct.c_int * len(vocab.entries))()
    width = max(1, len(plan.ids).bit_length())
    costs = (width, 8) if plan.objective == 'bytes' else (1, 1)
    lengths, streams = [], []
    for data in files:
        out = (ct.c_int * len(data))() if emit else None
        esc = ct.c_int()
        size = parse(data, len(data), edges, ends, penalty, *costs, counts, out, ct.byref(esc))
        if size < 0:
            raise MemoryError('parser state allocation failed')
        lengths.append((size, esc.value))
        if emit:
            streams.append(out[:size])
    return tuple(counts), lengths, streams


def encode(files, vocab, plan):
    if not plan.native:
        return run_dp(files, vocab, plan, emit=True)[2]
    ids = {vocab.entries[i]: i for i in plan.ids}
    rule = {pair: rank for rank, pair in enumerate(vocab.merges) if b''.join(pair) in ids}

    @lru_cache(maxsize=65536)
    def parse_run(data):
        parts = tuple(BYTE[b] for b in data)
        while len(parts) > 1:
            possible = (p for p in zip(parts, parts[1:]) if p in rule)
            best = min(possible, key=rule.__getitem__, default=None)
            if best is None:
                break
            parts = apply_pair(parts, best)
        return tuple(ids[p] if p in ids else -1-p[0] for p in parts)

    return [[token for word in RUNS.findall(data) for token in parse_run(word)] for data in files]

@lru_cache(maxsize=2)
def describe(files, vocab):
    start = time.perf_counter()
    occurrence = [0]*len(vocab.entries)
    support = [0]*len(vocab.entries)
    for i, value in enumerate(vocab.entries):
        for data in files:
            count = data.count(value)
            occurrence[i] += count
            support[i] += count > 0
    counts = run_dp(files, vocab, Plan(tuple(range(len(vocab.entries)))))[0]
    return occurrence, support, counts, time.perf_counter()-start


@lru_cache(maxsize=2)
def quotient(files, vocab):
    """E(0) membership in F_p after folding byte W2 mandatory blocks, base 2."""
    import numpy as np
    start = time.perf_counter()
    occurrence, support, _, _ = describe(files, vocab)
    letters = sorted(set(b''.join(files)) | set(b''.join(vocab.entries)))
    col = {b: i for i, b in enumerate(letters)}
    owners = Counter()
    for doc in files:
        owners.update(set(zip(doc, doc[1:])))
    blocks = set()
    for doc in files:
        left = 0
        for i, p in enumerate(zip(doc, doc[1:]), 1):
            if owners[p] < 2:
                blocks.add(doc[left:i])
                left = i
        if left < len(doc):
            blocks.add(doc[left:])

    def vector(word):
        v = [0]*len(letters)
        w = 1
        for b in word:
            j = col[b]
            v[j] = (v[j] + w) % PRIME
            w = (w*2) % PRIME
        return np.asarray(v, dtype=np.int64)

    basis = {}
    def residue(word):
        v = vector(word)
        for j in sorted(basis):
            if v[j]:
                v = (v - v[j]*basis[j]) % PRIME
        return v

    for block in sorted(blocks, key=lambda b: (len(b), b)):
        v = residue(block)
        nz = np.flatnonzero(v)
        if len(nz):
            j = int(nz[0])
            basis[j] = v * pow(int(v[j]), -1, PRIME) % PRIME
        if len(basis) == len(letters):
            break
    whole = set(files)
    eligible = set()
    for i, v in enumerate(vocab.entries):
        legal = len(v) == 1 or (support[i] >= 2 and v not in whole)
        if legal and not residue(v).any():
            eligible.add(i)
    metrics = dict(rank=len(basis), alphabet=len(letters), blocks=len(blocks),
                   eligible=len(eligible), appearing=sum(n > 0 for n in occurrence),
                   quotient_seconds=time.perf_counter()-start)
    return eligible, metrics


def ranks(order):
    by_id = [0]*len(order)
    for i, g in enumerate(order):
        by_id[g] = i
    return tuple(by_id)


def with_metrics(plan, metrics):
    return Plan(plan.ids, plan.native, plan.priority, plan.objective, metrics)


def trim(plan, counts):
    return Plan(tuple(g for g in plan.ids if counts[g]), plan.native, plan.priority, plan.objective)


def measure(lengths, plan):
    width = max(1, len(plan.ids).bit_length())
    token_units = sum(n+esc for n, esc in lengths)
    installed = len(plan.ids) + sum((n*width + 8*esc + 7)//8 for n, esc in lengths)
    return (installed, token_units) if plan.objective == 'bytes' else (token_units, installed)


def select_plans(files, vocab, cap, objective, use_quotient, common):
    start = time.perf_counter()
    occ, _, parsed, _ = common
    rank_info = {}
    eligible = set()
    if use_quotient:
        eligible, rank_info = quotient(files, vocab)
    select_start = time.perf_counter()
    ids = list(range(len(vocab.entries)))
    gain = [max(1, len(word)-1)*occ[i] for i, word in enumerate(vocab.entries)]
    importance = [max(1, len(word)-1)*parsed[i] for i, word in enumerate(vocab.entries)]
    frequency = sorted(ids, key=lambda g: (-gain[g], g))
    used = sorted(ids, key=lambda g: (-importance[g], -gain[g], g))
    # Restrict the construction to E(0) first, filling spare slots from the
    # same ordinary ordering. Under full rank the algebraic filter has no role.
    targeted = used
    if use_quotient and rank_info['rank'] < rank_info['alphabet']:
        targeted = sorted(used, key=lambda g: g not in eligible)
    best = None
    proposals = 0
    sizes = (cap,) if objective == 'tokens' else tuple(dict.fromkeys((cap, max(2, cap//2), max(2, cap//4))))
    for slots in sizes:
        limit = slots-1
        local_best = None
        def trial(order):
            nonlocal local_best, proposals
            proposals += 1
            plan = Plan(tuple(sorted(order[:limit])), objective=objective)
            c, _, _ = run_dp(files, vocab, plan)
            plan = trim(plan, c)
            c, lengths, _ = run_dp(files, vocab, plan)
            value = (*measure(lengths, plan), len(plan.ids), plan.ids)
            if local_best is None or value < local_best[0]:
                local_best = value, plan, c
        # Three initial proposals and two local replacement proposals per target
        # width. Compaction/reparse is identical including on duplicate seeds.
        for order in (ids, frequency, targeted):
            trial(order)
        for fraction in (16, 8):
            _, incumbent, c = local_best
            old = set(incumbent.ids)
            ordered = sorted(old, key=lambda g: (-c[g]*max(1, len(vocab.entries[g])-1), -gain[g], g))
            keep_count = max(0, min(len(ordered),limit)-max(1,limit//fraction))
            new = [g for g in frequency if g not in old]
            trial(ordered[:keep_count]+new+ordered[keep_count:])
        if best is None or local_best[0] < best[0]:
            best = local_best
    # Full setup time is recorded even when memoized across byte and token arms.
    finished = time.perf_counter()
    selection_s = finished-select_start
    return with_metrics(best[1], dict(proposals=proposals, full_dp_calls=2*proposals,
        elapsed_seconds=finished-start, selection_seconds=selection_s,
        shared_preprocessing_seconds=common[3],
        charged_phase_seconds=common[3]+selection_s+rank_info.get('quotient_seconds',0.0),
        **rank_info))


def fit(files, vocab, cap):
    """Batch specialization using only `files`; any returned Plan can be frozen."""
    if not 2 <= cap <= 256:
        raise ValueError('inclusive alphabet cap must be between 2 and 256')
    files = tuple(files)
    prefix = tuple(range(min(cap-1, len(vocab.entries))))
    base = Plan(prefix)
    counts, lengths, _ = run_dp(files, vocab, base)
    drop = trim(base, counts)
    best = drop
    for _ in range(3):
        by_use = sorted(range(len(counts)), key=lambda g: (-counts[g],g))
        candidate = Plan(prefix, priority=ranks(by_use))
        counts, alt, _ = run_dp(files, vocab, candidate)
        candidate = trim(candidate, counts)
        if sum(n+e for n,e in lengths) != sum(n+e for n,e in alt):
            raise AssertionError('tie refinement changed minimum token count')
        if (len(candidate.ids), candidate.ids) < (len(best.ids),best.ids):
            best = candidate
    out = dict(bpe_native=Plan(prefix,native=True), bpe_exact=base,
               drop_unused=drop,tie_aware=best)
    common = describe(files, vocab)
    for objective in ('tokens','bytes'):
        for name, enabled in (('ordinary', False), ('sixbit', True)):
            out[f'{name}_{objective}'] = select_plans(files,vocab,cap,objective,enabled,common)
    return out
