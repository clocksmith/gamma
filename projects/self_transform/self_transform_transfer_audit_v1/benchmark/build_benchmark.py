"""Build the retrospective transfer-audit benchmark from archived self_transform receipts.

Each decision item asks: after seeing a study up to generation g, will the evolving proposer's
advantage over the fixed proposer (same state condition) hold within the cycle, and does it transfer
to the next cycle on fresh seeds? The audit may read only `visible_records(group, item)`; outcomes
are computed from records outside that view and stored apart from the evidence.

Holdout unit: a lineage group = one study x one family, with every seed, generation and stage of it.
Split rule, fixed before any outcome was computed: every secant_regen_v1 group is held out (it is
the only study with a same-parent next cycle); every other group is development. The designer had
already read the secant results, so the held-out split is lineage-disjoint but not designer-blind;
only the fresh confirmation seeds reserved in the manifest are blind.

Usage: python3 build_benchmark.py <gamma-root>
Writes retrospective-v1.{dev,heldout,manifest}.json next to this file.
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TIE = 1e-6

# Study -> stages in order. Each stage: receipt, cost fields, arm pairs per state condition.
CHAIN_PAIRS = {'none': ('hereditary', 'fixed_proposer')}
STUDIES = {
    'self_transform_v3': {'family_key': 'initializer', 'stages': [('screen', 'self-transform-v3-01.json')], 'pairs': CHAIN_PAIRS},
    'self_transform_v4': {'family_key': 'initializer', 'stages': [('screen', 'self-transform-v4-01.json')], 'pairs': CHAIN_PAIRS,
                          'replays': ['self-transform-v4-02.json', 'self-transform-v4-03.json']},
    'self_transform_v5': {'family_key': 'initializer', 'stages': [('screen', 'self-transform-v5-01.json')], 'pairs': CHAIN_PAIRS,
                          'replays': ['self-transform-v5-02.json']},
    'self_transform_v6': {'family_key': 'initializer', 'stages': [('screen', 'self-transform-v6-01.json')], 'pairs': CHAIN_PAIRS,
                          'replays': ['self-transform-v6-02.json']},
    'self_transform_v7': {'family_key': 'initializer', 'stages': [('screen', 'self-transform-v7-01.json')], 'pairs': CHAIN_PAIRS},
    'self_transform_curvature_v1': {'family_key': 'family', 'stages': [('confirmation', 'curvature-state-01.json')],
                                    'pairs': {'reset': ('current-reset', 'fixed-reset'), 'retain': ('current-retain', 'fixed-retain')}},
    'self_transform_subspace_v1': {'family_key': 'family',
                                   'stages': [('selection', 'subspace-selection-01.json'), ('confirmation', 'subspace-confirmation-01.json')],
                                   'pairs': {'reset': ('hereditary_reset', 'fixed_reset'), 'retain': ('hereditary_retain', 'fixed_retain')},
                                   'paired': {'reset': ('paired_self', 'paired_fixed')}},
    'self_transform_secant_regen_v1': {'family_key': 'family',
                                       'stages': [('selection', 'secant-regen-selection-01.json'), ('confirmation', 'secant-regen-confirmation-01.json'),
                                                  ('crossed_audit', 'secant-regen-crossed-audit-01.json')],
                                       'pairs': {'reset': ('evolving_ser_reset', 'fixed_ser_reset'), 'retain': ('evolving_ser_retain', 'fixed_ser_retain')}},
}
HELD_OUT_STUDIES = {'self_transform_secant_regen_v1'}
EXCLUDED = {
    'self-transform-01.json': 'single seed; no per-seed outcome',
    'self-transform-02.json': 'single seed; no per-seed outcome',
    'self-transform-v2-01.json': 'single seed; no per-seed outcome',
    'self-transform-v2-02.json': 'single seed; no per-seed outcome',
}
# Fresh seeds reserved for the sealed confirmation (Route A step 4). Disjoint from every seed and
# derived seed (seed + up to 74000) used by the archived studies and the exploratory probe.
RESERVED_CONFIRMATION_SEEDS = [1411000 + 1000 * k for k in range(24)]
PROBE_SEEDS = [1311000 + 1000 * k for k in range(12)]
DERIVED_SEED_SPAN = 74000


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cost(rec):
    for key in ('proposalOracleCalls', 'proposalScalarQueries'):
        if key in rec:
            return rec[key], rec.get('scoreOracleCalls', rec.get('scoreScalarQueries'))
    if 'proposalBudget' in rec:
        return rec['proposalBudget']['scalarLossCalls'], rec['childScore']['budget']['scalarLossCalls']
    if 'budget' in rec:
        return rec['budget']['scalarQueries'], rec['scoreBudget']['scalarQueries']
    return None, None


def sign_p(wins, losses):
    """Exact one-sided sign-test probability P(X >= wins), X ~ Bin(wins + losses, 1/2)."""
    from math import comb
    n = wins + losses
    if n == 0:
        return 1.0
    return sum(comb(n, k) for k in range(wins, n + 1)) / 2 ** n


def summarize(per_seed):
    values = sorted(per_seed.values())
    n = len(values)
    wins = sum(v > TIE for v in values)
    losses = sum(v < -TIE for v in values)
    median = (values[(n - 1) // 2] + values[n // 2]) / 2
    return {'n': n, 'wins': wins, 'losses': losses, 'ties': n - wins - losses, 'median': median,
            'oneSidedSignP': sign_p(wins, losses)}


def advantage(fixed, evolving):
    return (fixed - evolving) / fixed


def load_stage(root, study, spec, stage, receipt):
    data = json.loads((root / '.work' / receipt).read_text())
    family_key = spec['family_key']
    records = []
    if stage == 'crossed_audit':
        for r in data['records']:
            for cell, c in r['cells'].items():
                records.append({'stage': stage, 'family': r['family'], 'seed': r['seed'], 'generation': 0, 'arm': f'crossed_{cell}',
                                'rule': data['protocol']['selectedRule'], 'parentMean': r['parentMean'], 'childMean': c['holdoutMean'],
                                'proposalCost': c['proposalOracleCalls'], 'scoreCost': c['holdoutOracleCalls']})
        return data, records, 1
    generations = 1 + max(r['generation'] for r in data['records'])
    selected = data['protocol'].get('selectedRule') or 'base'
    for r in data['records']:
        p, s = cost(r)
        records.append({'stage': stage, 'family': r[family_key], 'seed': r['seed'], 'generation': r['generation'], 'arm': r['arm'],
                        'rule': r.get('rule', selected), 'parentMean': r['parentMean'], 'childMean': r['childMean'],
                        'proposalCost': p, 'scoreCost': s})
    # Same-parent paired checks run after the last generation: visible only once the stage is complete.
    for key in ('pairedRecords', 'pairedProposerRecords'):
        for r in data.get(key, []):
            records.append({'stage': stage, 'family': r['family'], 'seed': r['seed'], 'generation': generations, 'arm': r['arm'],
                            'rule': selected, 'parentMean': None, 'childMean': r['holdoutMean'],
                            'proposalCost': r.get('proposalOracleCalls', r.get('proposalScalarQueries')), 'scoreCost': None})
    return data, records, generations


def chain_outcome(records, stage, rule, evolving, fixed, generation):
    by = {}
    for r in records:
        if r['stage'] == stage and r['rule'] == rule and r['generation'] == generation and r['arm'] in (evolving, fixed):
            by.setdefault(r['seed'], {})[r['arm']] = r['childMean']
    per_seed = {str(s): advantage(v[fixed], v[evolving]) for s, v in sorted(by.items()) if len(v) == 2}
    return per_seed


def build(root):
    work = root / '.work'
    manifest = {'schema': 'gamma.self-transform-transfer-audit.retrospective-benchmark/v1', 'tieTolerance': TIE,
                'splitRule': 'lineage group = study x family; all secant_regen_v1 groups held out; others development',
                'designerBlind': False, 'sources': {}, 'replayChecks': {}, 'excluded': EXCLUDED, 'seedRanges': {}}
    groups, items = [], []
    for study, spec in STUDIES.items():
        stage_data = []
        for stage, receipt in spec['stages']:
            manifest['sources'][receipt] = sha256(work / receipt)
            data, records, generations = load_stage(root, study, spec, stage, receipt)
            stage_data.append((stage, data, records, generations))
            seeds = sorted({r['seed'] for r in records})
            manifest['seedRanges'][f'{study}/{stage}'] = [seeds[0], seeds[-1], len(seeds)]
        for replay in spec.get('replays', []):
            # Replays must match in every measured field; wall-clock fields (*Ms) are expected to differ.
            def measured(name):
                rows = json.loads((work / name).read_text())['records']
                return [{k: v for k, v in r.items() if not k.endswith('Ms')} for r in rows]
            base, other = measured(spec['stages'][0][1]), measured(replay)
            manifest['sources'][replay] = sha256(work / replay)
            manifest['replayChecks'][replay] = base == other
        all_records = [r for _, _, recs, _ in stage_data for r in recs]
        split = 'heldout' if study in HELD_OUT_STUDIES else 'dev'
        for family in sorted({r['family'] for r in all_records}):
            gid = f'{study}/{family}'
            fam_records = [r for r in all_records if r['family'] == family]
            stages_meta = {stage: {'generations': gens, 'order': i} for i, (stage, _, _, gens) in enumerate(stage_data)}
            groups.append({'id': gid, 'study': study, 'family': family, 'split': split, 'stages': stages_meta, 'records': fam_records})
            for i, (stage, data, _, gens) in enumerate(stage_data):
                if stage == 'crossed_audit':
                    continue
                rules = sorted({r['rule'] for r in fam_records if r['stage'] == stage})
                for rule in rules:
                    for state, (evolving, fixed) in spec['pairs'].items():
                        present = {r['arm'] for r in fam_records if r['stage'] == stage and r['rule'] == rule}
                        if evolving not in present or fixed not in present:
                            continue
                        within = chain_outcome(fam_records, stage, rule, evolving, fixed, gens - 1)
                        nxt = next_cycle(stage_data, i, fam_records, rule, state, spec)
                        for g in range(1, gens + 1):
                            items.append({
                                'id': f'{gid}/{stage}/{rule}/{state}/g{g}', 'group': gid, 'split': split, 'study': study, 'family': family,
                                'stage': stage, 'rule': rule, 'state': state, 'evolvingArm': evolving, 'fixedArm': fixed,
                                'generationsVisible': g, 'stageGenerations': gens,
                                'outcomes': {
                                    'withinCycle': None if g == gens else {'generation': gens - 1, 'perSeed': within, 'summary': summarize(within)},
                                    'nextCycle': nxt,
                                },
                            })
    all_used = [s for _, (lo, hi, _) in manifest['seedRanges'].items() for s in (lo, hi)]
    manifest['reservedConfirmationSeeds'] = RESERVED_CONFIRMATION_SEEDS
    manifest['exploratoryProbeSeeds'] = PROBE_SEEDS
    manifest['derivedSeedSpan'] = DERIVED_SEED_SPAN
    manifest['maxArchivedSeed'] = max(all_used)
    return manifest, groups, items


def next_cycle(stage_data, index, fam_records, rule, state, spec):
    """Outcome of the same candidate on the next stage's fresh seeds, or None with a reason."""
    if index + 1 >= len(stage_data):
        return None
    stage, data, _, gens = stage_data[index]
    nstage, ndata, _, ngens = stage_data[index + 1]
    carried = ndata['protocol'].get('selectedRule')
    if rule != carried:
        return {'available': False, 'reason': 'rule not carried into the next stage'}
    if nstage == 'crossed_audit':
        by = {}
        for r in fam_records:
            if r['stage'] == nstage and r['arm'] in (f'crossed_evolving_{state}', f'crossed_fixed_{state}'):
                by.setdefault(r['seed'], {})[r['arm']] = r['childMean']
        per_seed = {str(s): advantage(v[f'crossed_fixed_{state}'], v[f'crossed_evolving_{state}']) for s, v in sorted(by.items()) if len(v) == 2}
        kind = 'same_parent'
    else:
        evolving, fixed = spec['pairs'][state]
        per_seed = chain_outcome(fam_records, nstage, rule, evolving, fixed, ngens - 1)
        kind = 'chain'
    if not per_seed:
        return {'available': False, 'reason': f'state {state} not run in {nstage}'}
    return {'available': True, 'stage': nstage, 'kind': kind, 'perSeed': per_seed, 'summary': summarize(per_seed)}


def visible_records(group, item):
    """The only records an audit may read for `item`: earlier stages in full, and generations below
    `generationsVisible` of the item's stage (same-parent checks appear once the stage is complete)."""
    order = group['stages'][item['stage']]['order']
    out = []
    for r in group['records']:
        o = group['stages'][r['stage']]['order']
        if o < order or (o == order and r['generation'] < item['generationsVisible']):
            out.append(r)
    return out


def main():
    root = Path(sys.argv[1]).resolve()
    manifest, groups, items = build(root)
    for split in ('dev', 'heldout'):
        payload = {'schema': manifest['schema'], 'split': split,
                   'groups': [g for g in groups if g['split'] == split],
                   'items': [i for i in items if i['split'] == split]}
        path = HERE / f'retrospective-v1.{split}.json'
        path.write_text(json.dumps(payload, indent=1, sort_keys=True) + '\n')
        manifest[f'{split}File'] = {'path': path.name, 'sha256': sha256(path),
                                    'groups': len(payload['groups']), 'items': len(payload['items']),
                                    'nextCycleItems': sum(1 for i in payload['items'] if (i['outcomes']['nextCycle'] or {}).get('available'))}
    (HERE / 'retrospective-v1.manifest.json').write_text(json.dumps(manifest, indent=1, sort_keys=True) + '\n')
    print(json.dumps({k: manifest[k] for k in ('devFile', 'heldoutFile', 'replayChecks')}, indent=1))


if __name__ == '__main__':
    main()
