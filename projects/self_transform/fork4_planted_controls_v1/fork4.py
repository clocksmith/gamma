"""Four-arm matched-state fork: a reusable protocol for attributing
self-improvement, with planted controls and the published comparison designs.

A *setting* supplies five operations (see digits_setting.py, secant_setting.mjs):
  init(unit_seed) -> state
  run(state, steps, stream, pull=None) -> state   (fixed proposer; pull plants a real proposer gain)
  reset_history(state) -> state
  oracle(parent, unit_seed) -> phi_star           (uncharged; defines the planted gain)
  score(state, unit_seed) -> held-out loss

The system under test continues from the fork with either a planted real
proposer gain (pull strength lam, nominal compute A) or a planted spurious gain
(the same fixed proposer trained for A + extra steps). Four designs judge it:

  fork4            evolving arm vs fixed arm given the system's metered compute, same parent
                   (also runs the untouched copy and a proposer frozen at the fork)
  before_after     evolving arm vs untouched parent                      (STOP Fig. 4, DGM Sec. 4.4)
  ablation_iter    evolving whole run vs independent fixed run, nominal steps   (DGM Algorithm 2)
  ablation_compute evolving whole run vs independent fixed run, same compute    (PBT, Zhao and Ou)

Whole runs share the initial state and held-out set with the system run but
draw their own training stream, as independent reruns do.
"""
import json
import math

# ---------------------------------------------------------------- unit runner
def budgets_for(conditions, A):
    return sorted({A} | {A + c.get('extra', 0) for c in conditions})


def run_unit(setting, unit_seed, P, A, conditions):
    """One unit: every arm every design needs, from one initial state.

    Streams: each run takes an environment stream (the data or tasks that train
    the target) and a private proposer stream. 'Shared' fork arms use the same
    post-fork environment stream; every arm keeps its own private stream, so no
    two arms are bit-identical.
    """
    s = unit_seed
    init = setting.init(s)
    p = setting.reset_history(setting.run(init, P, [s, 1], [s, 2]))       # system prefix = fork parent
    q_ind = setting.reset_history(setting.run(init, P, [s, 3], [s, 4]))   # independent rerun prefix
    q_crn = setting.reset_history(setting.run(init, P, [s, 1], [s, 4]))   # rerun sharing the env stream
    phi_star = setting.oracle(p, s)
    sc = lambda st: setting.score(st, s)
    rec = {'unit_seed': s, 'U': sc(p)}
    for key in ('F_sh', 'Z_sh', 'F_in', 'Q_in', 'Q_crn', 'E_sh', 'E_in'):
        rec[key] = {}
    for b in budgets_for(conditions, A):
        k = str(b)
        rec['F_sh'][k] = sc(setting.run(p, b, [s, 10], [s, 11, b]))
        rec['Z_sh'][k] = sc(setting.run(p, b, [s, 10], [s, 12, b]))
        rec['F_in'][k] = sc(setting.run(p, b, [s, 13, b], [s, 11, b]))
        rec['Q_in'][k] = sc(setting.run(q_ind, b, [s, 14, b], [s, 15, b]))
        rec['Q_crn'][k] = sc(setting.run(q_crn, b, [s, 10], [s, 15, b]))
    for i, c in enumerate(conditions):
        steps = A + c.get('extra', 0)
        pull = (c['lam'], phi_star) if c.get('lam') else None
        rec['E_sh'][c['name']] = sc(setting.run(p, steps, [s, 10], [s, 16, i], pull=pull))
        rec['E_in'][c['name']] = sc(setting.run(p, steps, [s, 17, i], [s, 16, i], pull=pull))
    return rec


# ---------------------------------------------------------------- design view
# Published designs (baselines) and the protocol. The two *_ind / *_crn variants
# marked 'secondary' are constructed comparisons reported with equal prominence.
DESIGNS = ('fork4', 'before_after', 'ablation_iter', 'ablation_compute', 'fork4_ind', 'ablation_compute_crn', 'fork3')
BASELINES = ('before_after', 'ablation_iter', 'ablation_compute')
PRIMARY = ('fork4', 'before_after', 'ablation_iter', 'ablation_compute')


def unit_cost(design, P, A, a_sys):
    """Training steps charged per unit (evaluation is not charged in any design)."""
    return {
        'fork4': P + 3 * a_sys,            # fixed, frozen-at-fork and evolving arms; untouched copy is free
        'fork4_ind': P + 3 * a_sys,
        'fork3': P + 2 * a_sys,            # fork4 without the frozen-at-fork arm
        'before_after': P + a_sys,
        'ablation_iter': 2 * P + a_sys + A,
        'ablation_compute': 2 * P + 2 * a_sys,
        'ablation_compute_crn': 2 * P + 2 * a_sys,
    }[design]


def effect(design, rec, cond, A):
    """Relative loss reduction of the system vs the design's comparator (positive favours the system)."""
    a = str(A + cond.get('extra', 0))
    n = cond['name']
    e, ref = {
        'fork4': (rec['E_sh'][n], rec['F_sh'][a]),
        'fork4_ind': (rec['E_in'][n], rec['F_in'][a]),
        'fork3': (rec['E_sh'][n], rec['F_sh'][a]),
        'before_after': (rec['E_in'][n], rec['U']),
        'ablation_iter': (rec['E_in'][n], rec['Q_in'][str(A)]),
        'ablation_compute': (rec['E_in'][n], rec['Q_in'][a]),
        'ablation_compute_crn': (rec['E_sh'][n], rec['Q_crn'][a]),
    }[design]
    return (ref - e) / ref


def frozen_check(rec, cond, A):
    """Fixed arm vs proposer frozen at the fork (same rule here, so a null check)."""
    a = str(A + cond.get('extra', 0))
    return (rec['F_sh'][a] - rec['Z_sh'][a]) / rec['F_sh'][a]


def sign_p(wins, losses):
    n = wins + losses
    if n == 0:
        return 1.0
    return sum(math.comb(n, k) for k in range(wins, n + 1)) / 2 ** n


def median(v):
    s = sorted(v)
    n = len(s)
    return (s[(n - 1) // 2] + s[n // 2]) / 2


def experiment_stats(values, tol=1e-12):
    wins = sum(x > tol for x in values)
    losses = sum(x < -tol for x in values)
    return {'n': len(values), 'median': median(values), 'wins': wins, 'losses': losses, 'p': sign_p(wins, losses)}


def experiments(records, design, cond, P, A, budget):
    """Disjoint consecutive blocks of units, block size fixed by equal compute."""
    a_sys = A + cond.get('extra', 0)
    n = budget // unit_cost(design, P, A, a_sys)
    out = []
    for start in range(0, len(records) - n + 1, n):
        out.append(experiment_stats([effect(design, r, cond, A) for r in records[start:start + n]]))
    return n, out


# ---------------------------------------------------------------- decisions
def decide_fixed(exp, alpha):
    return exp['p'] <= alpha and exp['median'] > 0


def quantile_higher(values, q):
    s = sorted(values)
    return s[min(len(s) - 1, math.ceil(q * len(s)) - 1)]


def analyse(records, conditions, P, A, n_ref, alpha, fpr_target):
    """Fixed-rule rates and cross-fitted equal-FPR power for every design."""
    budget = n_ref * unit_cost('fork4', P, A, A)
    nulls = [c for c in conditions if c['kind'] != 'real']
    reals = [c for c in conditions if c['kind'] == 'real']
    out = {'budget_steps_per_experiment': budget, 'designs': {}}
    for d in DESIGNS:
        per = {}
        exps = {}
        for c in conditions:
            n, ex = experiments(records, d, c, P, A, budget)
            exps[c['name']] = ex
            per[c['name']] = {
                'kind': c['kind'], 'units_per_experiment': n, 'experiments': len(ex),
                'fixed_rule_rate': sum(decide_fixed(e, alpha) for e in ex) / len(ex),
                'median_of_medians': median([e['median'] for e in ex]),
            }
        # Two-fold cross-fitting: thresholds from one half of the experiments
        # (worst case over null and spurious conditions), rates on the other half.
        folds = []
        for k in (0, 1):
            cal = lambda ex: [e for i, e in enumerate(ex) if i % 2 == k]
            ev = lambda ex: [e for i, e in enumerate(ex) if i % 2 != k]
            thr = max(quantile_higher([e['median'] for e in cal(exps[c['name']])], 1 - fpr_target) for c in nulls)
            folds.append({
                'threshold': thr,
                'fpr': {c['name']: sum(e['median'] > thr for e in ev(exps[c['name']])) / len(ev(exps[c['name']])) for c in nulls},
                'power': {c['name']: sum(e['median'] > thr for e in ev(exps[c['name']])) / len(ev(exps[c['name']])) for c in reals},
            })
        eq = {
            'thresholds': [f['threshold'] for f in folds],
            'fpr': {c['name']: sum(f['fpr'][c['name']] for f in folds) / 2 for c in nulls},
            'power': {c['name']: sum(f['power'][c['name']] for f in folds) / 2 for c in reals},
        }
        eq['mean_power'] = sum(eq['power'].values()) / len(reals)
        eq['max_fpr'] = max(eq['fpr'].values())
        out['designs'][d] = {'conditions': per, 'equal_fpr': eq}
    return out


def promotion(result, fpr_target, min_gap=0.10):
    """Rung 3 promotion rule for one setting (see PROTOCOL.md, section 6)."""
    d = result['designs']
    f = d['fork4']
    checks = {}
    # (a) fixed-rule false-positive rate of fork4 within target + 2 Monte Carlo SE, every null/spurious condition.
    a_ok = {}
    for name, c in f['conditions'].items():
        if c['kind'] == 'real':
            continue
        se = math.sqrt(fpr_target * (1 - fpr_target) / c['experiments'])
        a_ok[name] = c['fixed_rule_rate'] <= fpr_target + 2 * se
    checks['a_fixed_rule_fpr'] = a_ok

    def mean_var(design):
        conds = d[design]['conditions']
        pw = d[design]['equal_fpr']['power']
        return sum(p * (1 - p) / conds[k]['experiments'] for k, p in pw.items()) / len(pw) ** 2

    b_ok, c_ok = {}, {}
    for base in BASELINES:
        gap = f['equal_fpr']['mean_power'] - d[base]['equal_fpr']['mean_power']
        se = math.sqrt(mean_var('fork4') + mean_var(base))
        b_ok[base] = {'gap': gap, 'se': se, 'pass': gap > max(min_gap, 2 * se)}
        per = {}
        for k, p in f['equal_fpr']['power'].items():
            q = d[base]['equal_fpr']['power'][k]
            se_k = math.sqrt(p * (1 - p) / f['conditions'][k]['experiments'] + q * (1 - q) / d[base]['conditions'][k]['experiments'])
            per[k] = p >= q - 2 * se_k
        c_ok[base] = per
    checks['b_mean_power_gap'] = b_ok
    checks['c_no_size_worse'] = c_ok
    passed = all(a_ok.values()) and all(v['pass'] for v in b_ok.values()) and all(all(v.values()) for v in c_ok.values())
    return {'pass': passed, 'checks': checks}


def ground_truth(records, conditions, A):
    """Pool-wide median effect of each planted system vs the compute-matched fixed arm."""
    return {c['name']: median([effect('fork4', r, c, A) for r in records]) for c in conditions}


def dump(obj, path):
    with open(path, 'w') as f:
        json.dump(obj, f, indent=1)
        f.write('\n')
