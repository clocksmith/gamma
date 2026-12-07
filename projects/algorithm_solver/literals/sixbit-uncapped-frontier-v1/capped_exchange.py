"""Development-only search within one exchange of the published 72-entry dictionary."""
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import signal
import argparse

HERE = Path(__file__).resolve().parent
CORPUS = ('capacity-deficit-race-v1/instances-a.json',
          '89b020c6ee4a39fb547021db20af13a3a12be06f17a094455a7e67eb6a9a0ecc')
START = ('capacity-ladder-v1/real-corpora.json',
         '2d2134bfbadaa42b936b420bf9d001821c967013cf5edf45df1d24a0fe579582')


def pinned(spec):
    data = (HERE.parent / spec[0]).read_bytes()
    if sha256(data).hexdigest() != spec[1]:
        raise ValueError(f'input changed: {spec[0]}')
    return json.loads(data)


def blocks(texts):
    support = Counter()
    for text in texts:
        support.update(set(zip(text, text[1:])))
    pieces = set()
    for text in texts:
        start = 0
        for i, pair in enumerate(zip(text, text[1:]), 1):
            if support[pair] == 1:
                pieces.add(text[start:i])
                start = i
        pieces.add(text[start:])
    return sorted(pieces, key=lambda x: (len(x), x))


def arcs(piece, words):
    edges = [[] for _ in piece]
    for word in words:
        index = piece.find(word)
        while index != -1:
            edges[index].append((word, index + len(word)))
            index = piece.find(word, index + 1)
    return edges


def spells(piece, edges, removed, extra=None):
    seen = bytearray(len(piece) + 1)
    seen[0] = 1
    for i, choices in enumerate(edges):
        if seen[i]:
            for word, end in choices:
                if word not in removed:
                    seen[end] = 1
            if extra and piece.startswith(extra, i):
                seen[i + len(extra)] = 1
    return bool(seen[-1])


def run(texts, words, receipt, cap=None):
    pieces = blocks(texts)
    edges = {p: arcs(p, words) for p in pieces}
    assert all(spells(p, edges[p], ()) for p in pieces)
    mandatory = set(p for p in pieces if len(p) == 1)
    free = sorted(set(words) - mandatory)
    receipt.update(mandatory_singletons=len(mandatory), removable_entries=len(free),
                   pairs_total=len(free)*(len(free)-1)//2, pairs_finished=0)
    for w in free:
        if all(spells(p, edges[p], {w}) for p in pieces):
            return sorted(set(words) - {w})
    for a, b in combinations(free, 2):
        removed = {a, b}
        failing = [p for p in pieces if (a in p or b in p) and not spells(p, edges[p], removed)]
        if not failing:
            return sorted(set(words) - removed)
        # A new word must occur in every previously unspellable block. Every
        # substring of the shortest failing block is therefore a superset.
        shortest = failing[0]
        candidates = {shortest[i:j] for i in range(len(shortest)) for j in range(i+1,len(shortest)+1)}
        for extra in sorted(candidates, key=lambda x:(len(x),x)):
            if cap is not None and len(extra.encode('utf-8')) > cap:
                continue
            if extra in words or extra in texts or any(extra not in p for p in failing):
                continue
            if len(extra)>1 and sum(extra in s for s in texts)<2:
                continue
            if all(spells(p, edges[p], removed, extra) for p in failing):
                return sorted((set(words) - removed) | {extra})
        receipt['pairs_finished'] += 1
    return None


def deadline(*_):
    raise TimeoutError


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--cap', type=int, choices=[160])
    cap = parser.parse_args().cap
    texts = pinned(CORPUS)['corpora']['A08']['programs']
    words = pinned(START)['corpora']['families/A08']['dictionary']
    result = {'dataset':'A08', 'design':'known development instance', 'initial_entries':len(words)}
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(120)
    try:
        result['cap_bytes'] = cap
        witness = run(texts, words, result, cap)
        if witness is None:
            result['status'] = 'no witness in frozen exchange neighborhood'
        else:
            result.update(status='candidate, independent replay required', dictionary=witness,
                          entries=len(witness), max_entry_bytes=max(len(w.encode()) for w in witness))
    except TimeoutError:
        result['status'] = 'timeout, neighborhood incomplete'
    finally:
        signal.alarm(0)
    print(json.dumps(result, indent=2))
