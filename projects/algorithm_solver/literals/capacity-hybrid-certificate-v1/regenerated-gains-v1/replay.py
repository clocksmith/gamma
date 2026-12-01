#!/usr/bin/env python3
"""Replay the 12 additional feasible decisions without running a solver."""

from pathlib import Path
import hashlib
import json
import sys

HERE = Path(__file__).resolve().parent
PANEL = HERE.parent
sys.path.insert(0, str(PANEL))
from score import canonical_budget_probes
from verify_independent import verify_dictionary_w2


def require(condition, message):
    if not condition:
        raise ValueError(message)


def replay():
    corpora, measurements = {}, {}
    for stratum in ('hard', 'ordinary'):
        corpora.update(json.loads((PANEL / f'instances-{stratum}.json').read_text())['corpora'])
        measurements.update(json.loads((PANEL / f'fresh-measurements-{stratum}.json').read_text())['measurements'])
    gains = {}
    for corpus_id, arms in measurements.items():
        baseline = arms['r3_baseline_only']
        improved = arms['r3_baseline_plus_gated_tree']
        baseline_upper = baseline['verified_certified_interval'][1]
        improved_upper = improved['verified_certified_interval'][1]
        probes = canonical_budget_probes(baseline['rank'], baseline['alphabet'])
        budgets = [budget for budget in probes if improved_upper <= budget < baseline_upper]
        if budgets:
            gains[corpus_id] = budgets
    witnesses = {path.stem: path for path in (HERE / 'witnesses').glob('*.json')}
    require(witnesses.keys() == gains.keys(), 'Archive coverage differs from the frozen decisions')
    count = 0
    for corpus_id, budgets in sorted(gains.items()):
        record = json.loads(witnesses[corpus_id].read_text())
        corpus = corpora[corpus_id]
        programs = corpus['programs']
        require(record['id'] == corpus_id and record['kind'] == 'regenerated_witness',
                f'{corpus_id}: unexpected identity or origin')
        require(record['source_pin'] == corpus['pin'], f'{corpus_id}: wrong source pin')
        require(len(record['inputs']) == len(programs), f'{corpus_id}: wrong number of inputs')
        for item, frozen_file, program in zip(record['inputs'], corpus['files'], programs, strict=True):
            data = program.encode('utf-8')
            digest = hashlib.sha256(data).hexdigest()
            require(item['file'] == frozen_file and item['sha256'] == digest == frozen_file['sha256']
                    and len(data) == frozen_file['bytes'], f'{corpus_id}: input hash mismatch')
        size = verify_dictionary_w2(programs, record['dictionary'])
        require(size == record['size'], f'{corpus_id}: wrong dictionary size')
        require(record['budgets_requested'] == record['budgets_verified'] == budgets,
                f'{corpus_id}: archive does not name the frozen budgets exactly')
        for budget in budgets:
            require(size <= budget, f'{corpus_id}: witness exceeds budget {budget}')
            print(f'{corpus_id}@{budget}: verified ({size} entries)', flush=True)
            count += 1
    require((len(witnesses), count) == (10, 12), 'Unexpected panel gain total')
    print(f'VERIFIED {count} feasible decisions across {len(witnesses)} corpora')


if __name__ == '__main__':
    replay()
