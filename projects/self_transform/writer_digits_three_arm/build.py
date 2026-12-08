"""Train 10 arms (3x2 proposer-history decomposition + controls) on public training data only."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import time
import numpy as np

TRAIN_HASH = 'e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd'
SHAPE = (65, 10)
PREFIX = 16
STEPS = 24
PILOT = 1487215
ORACLE = [0, 0]  # calls and processed example gradients, including rejected line-search points
CROSSED = (
    'identity_reset', 'identity_retain',
    'frozen_learned_reset', 'frozen_learned_retain',
    'evolving_reset', 'evolving_retain',
)
RATES = {
    **{name: [.005, .012, .025, .05] for name in CROSSED},
    'tuned_sgd': [.1, .3, 1., 3.],
    'tuned_adam': [.003, .01, .03, .1],
    'tuned_lbfgs': [.25, .5, 1., 2.],
}


def digest(array):
    return sha256(np.ascontiguousarray(array, dtype='<f8').tobytes()).hexdigest()


def data(file):
    if sha256(file.read_bytes()).hexdigest() != TRAIN_HASH:
        raise ValueError('Expected the original UCI training file')
    raw = np.loadtxt(file, delimiter=',', dtype=np.int32)
    if raw.shape != (3823, 65):
        raise ValueError(raw.shape)
    x = np.column_stack([raw[:, :64] / 16., np.ones(len(raw))])
    y = np.eye(10)[raw[:, 64]]
    order = np.random.default_rng(15485863).permutation(len(raw))
    return (x[order[:3072]], y[order[:3072]]), (x[order[3072:]], y[order[3072:]])


def loss_grad(w, batch):
    x, y = batch
    ORACLE[0] += 1
    ORACLE[1] += len(x)
    logits = x @ w
    logits -= logits.max(axis=1, keepdims=True)
    exps = np.exp(logits)
    sums = exps.sum(axis=1, keepdims=True)
    loss = np.mean(np.log(sums[:, 0]) - (y * logits).sum(axis=1))
    return float(loss), x.T @ (exps / sums - y) / len(x)


def normalized(v):
    return v / max(np.sqrt(np.mean(v * v)), 1.e-8)


@dataclass
class State:
    w: np.ndarray
    phi: np.ndarray
    inner: np.ndarray
    outer: np.ndarray


def meta(state, a, b, rate, proposer_scale):
    # Both the classifier and the update operator take a diagonally scaled momentum step.
    _, g = loss_grad(state.w, a)
    inner = .8 * state.inner + .2 * g
    delta = -rate * np.exp(state.phi) * normalized(inner)
    w = state.w + delta
    _, future = loss_grad(w, b)
    # One-step local hypergradient, holding the current inner momentum constant.
    outer = .8 * state.outer + .2 * (future * delta)
    phi = np.clip(state.phi - .025 * proposer_scale * normalized(outer), -1.5, 1.5)
    return State(w, phi, inner, outer)


def parent(seed, train):
    rng = np.random.default_rng(seed)
    w = rng.normal(0., .01, SHAPE)
    halves = np.array_split(rng.permutation(len(train[0])), 2)
    batches = [(train[0][idx], train[1][idx]) for idx in halves]
    zero = np.zeros(SHAPE)
    state = State(w, zero, zero, zero)
    for i in range(PREFIX):
        state = meta(state, batches[i % 2], batches[(i + 1) % 2], .025, np.exp(state.phi))
    return state, batches


def lbfgs_direction(grad, memory):
    q = grad.copy()
    alphas = []
    for s, y, rho in reversed(memory):
        a = rho * np.vdot(s, q)
        alphas.append(a)
        q -= a * y
    if memory:
        s, y, _ = memory[-1]
        q *= np.vdot(s, y) / np.vdot(y, y)
    for (s, y, rho), alpha in zip(memory, reversed(alphas)):
        q += s * (alpha - rho * np.vdot(y, q))
    return -q


def conventional(w0, train, name, rate):
    # Each call uses 3,072 examples, the same cost as the two learned half-gradients.
    w, velocity, second = w0.copy(), np.zeros(SHAPE), np.zeros(SHAPE)
    memory, accepted, trial_rate = [], None, rate
    for t in range(1, STEPS + 1):
        loss, g = loss_grad(w, train)
        if name == 'tuned_sgd':
            velocity = .9 * velocity + g
            w -= rate * velocity
        elif name == 'tuned_adam':
            velocity = .9 * velocity + .1 * g
            second = .999 * second + .001 * g * g
            w -= rate * (velocity / (1. - .9**t)) / (np.sqrt(second / (1. - .999**t)) + 1e-8)
        else:
            # Charge every Armijo trial, including rejected trials, to the same budget.
            if accepted is not None:
                old_w, old_loss, old_g, direction = accepted
                if loss > old_loss + 1e-4 * trial_rate * np.vdot(old_g, direction):
                    trial_rate *= .5
                    w = old_w + trial_rate * direction
                    continue
                s, y = w - old_w, g - old_g
                sy = np.vdot(s, y)
                if sy > 1e-12:
                    memory = (memory + [(s, y, 1. / sy)])[-10:]
            accepted = w.copy(), loss, g, lbfgs_direction(g, memory)
            trial_rate = rate
            w = accepted[0] + trial_rate * accepted[3]
    # Last proposed L-BFGS point has not passed the line search.
    return accepted[0] if name == 'tuned_lbfgs' else w


def fork(state, batches, train, name, rate):
    if name.startswith('tuned_'):
        return conventional(state.w, train, name, rate)
    if name.endswith('_reset'):
        state = State(state.w, state.phi, state.inner, np.zeros_like(state.outer))
    arm = name.rsplit('_', 1)[0]
    fixed_scale = 1.0 if arm == 'identity' else (np.exp(state.phi) if arm == 'frozen_learned' else None)
    for i in range(STEPS):
        scale = np.exp(state.phi) if arm == 'evolving' else fixed_scale
        state = meta(state, batches[i % 2], batches[(i + 1) % 2], rate, scale)
    return state.w


def main():
    parser = argparse.ArgumentParser()
    for name in ('train', 'seeds', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    seeds = json.loads(args.seeds.read_text())['seeds']
    if len(seeds) != 48 or len(set(seeds)) != 48 or PILOT in seeds or not all(type(i) is int and 0 <= i < 2**32 for i in seeds):
        raise ValueError('Require 48 distinct confirmatory uint32 seeds, separate from calibration')
    args.output.mkdir(exist_ok=False, parents=True)
    began = time.monotonic()
    train, val = data(args.train)
    state, batches = parent(PILOT, train)
    calibration_budgets = {}
    calibration, rates = {}, {}
    for name, grid in RATES.items():
        start = ORACLE.copy()
        scores = [loss_grad(fork(state, batches, train, name, rate), val)[0] for rate in grid]
        used = [end - old for old, end in zip(start, ORACLE)]
        if used[1] != 4 * (STEPS * 3072 + len(val[0])):
            raise AssertionError('Calibration budget mismatch')
        calibration_budgets[name] = used
        rates[name] = grid[int(np.argmin(scores))]
        calibration[name] = scores
    # Equal weights for all six calibration cells; every crossed outcome uses the same rate.
    joint_scores = np.mean([calibration[name] for name in CROSSED], axis=0)
    joint_rate = RATES[CROSSED[0]][int(np.argmin(joint_scores))]
    rates.update({name: joint_rate for name in CROSSED})
    names = ['static_parent', *CROSSED, 'tuned_adam', 'tuned_sgd', 'tuned_lbfgs']
    arrays = {name: [] for name in names}
    records, budgets = [], {}
    for seed in seeds:
        pre = ORACLE.copy()
        state, batches = parent(seed, train)
        prefix = [end - old for old, end in zip(pre, ORACLE)]
        if prefix != [2 * PREFIX, 3072 * PREFIX]:
            raise AssertionError('Prefix budget mismatch')
        records.append({
            'seed': seed,
            'parent': {k: digest(v) for k, v in vars(state).items()},
            'rms_learned_log_scale': float(np.sqrt(np.mean(state.phi**2))),
        })
        for name in names:
            start = ORACLE.copy()
            w = state.w if name == 'static_parent' else fork(state, batches, train, name, rates[name])
            calls, work = [end - old for old, end in zip(start, ORACLE)]
            if work != (0 if name == 'static_parent' else STEPS * 3072):
                raise AssertionError('Fork budget mismatch')
            observed = {
                'prefix_example_gradients': prefix[1],
                'fork_example_gradients': work,
                'prefix_half_batch_calls': prefix[0],
                'fork_calls': calls,
            }
            if budgets.setdefault(name, observed) != observed:
                raise AssertionError('Counts changed across seeds')
            if not np.isfinite(w).all():
                raise ValueError('Nonfinite weights')
            arrays[name].append(w)
    models = args.output / 'models.npz'
    np.savez_compressed(models, seeds=np.array(seeds), **{n: np.stack(v) for n, v in arrays.items()})
    result = {
        'model_sha256': sha256(models.read_bytes()).hexdigest(),
        'train_sha256': TRAIN_HASH,
        'seed_manifest_sha256': sha256(args.seeds.read_bytes()).hexdigest(),
        'records': records,
        'arm_budgets': budgets,
        'calibration_budgets': calibration_budgets,
        'calibration_validation_nll': calibration,
        'rates': rates,
        'elapsed_seconds': time.monotonic() - began,
    }
    (args.output / 'ledger.json').write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    main()
