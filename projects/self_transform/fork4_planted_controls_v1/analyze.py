"""Score one setting: python3 analyze.py CONFIG.json UNITS.jsonl OUT.json

Applies the frozen decision rule, the cross-fitted equal-false-positive
comparison and the rung 3 promotion rule (PROTOCOL.md) to the unit records.
"""
import hashlib
import json
import sys
import fork4

ALPHA = 0.025
FPR_TARGET = 0.05
N_REF = 12


def main():
    cfg_path, units_path, out_path = sys.argv[1:4]
    cfg = json.load(open(cfg_path))
    raw = open(units_path, 'rb').read()
    recs = [json.loads(line) for line in raw.decode().splitlines()]
    seeds = [r['unit_seed'] for r in recs]
    if len(set(seeds)) != len(seeds):
        raise ValueError('duplicate units')
    result = fork4.analyse(recs, cfg['conditions'], cfg['P'], cfg['A'], N_REF, ALPHA, FPR_TARGET)
    out = {
        'units_sha256': hashlib.sha256(raw).hexdigest(),
        'config_sha256': hashlib.sha256(open(cfg_path, 'rb').read()).hexdigest(),
        'units': len(recs),
        'alpha': ALPHA, 'fpr_target': FPR_TARGET, 'n_ref': N_REF,
        'ground_truth_fork_median': fork4.ground_truth(recs, cfg['conditions'], cfg['A']),
        'ground_truth_by_design': {d: {c['name']: fork4.median([fork4.effect(d, r, c, cfg['A']) for r in recs]) for c in cfg['conditions']} for d in fork4.DESIGNS},
        'frozen_vs_fixed_median': {c['name']: fork4.median([fork4.frozen_check(r, c, cfg['A']) for r in recs]) for c in cfg['conditions']},
        'result': result,
        'promotion': fork4.promotion(result, FPR_TARGET),
    }
    fork4.dump(out, out_path)
    p = out['promotion']
    print(json.dumps({'promotion_pass': p['pass'],
                      'mean_power': {d: round(v['equal_fpr']['mean_power'], 3) for d, v in result['designs'].items()},
                      'max_fpr_equal': {d: round(v['equal_fpr']['max_fpr'], 3) for d, v in result['designs'].items()}}, indent=1))


if __name__ == '__main__':
    main()
