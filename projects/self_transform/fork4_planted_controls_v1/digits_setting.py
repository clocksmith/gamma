"""Handwritten-digits setting for the four-arm fork planted-control study.

The learned rule phi (per-coefficient log step scale) trains a softmax classifier
w; a proposer updates phi from a one-step hypergradient (as in
../writer_digits_three_arm/build.py). The fixed improver uses the identity
proposer. A planted real proposer gain pulls phi toward an oracle rule phi_star
with strength lam after every proposer update (charged zero oracle calls). A
planted spurious gain is extra training steps with the fixed proposer.

Every arm draws its own minibatch stream, so arms that share a parent still
differ by ordinary training noise.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
TRAIN = HERE.parent / 'writer_digits_three_arm' / 'data' / 'optdigits.tra'
TEST = HERE.parent / 'writer_digits_three_arm' / 'data' / 'optdigits.tes'
TRAIN_HASH = 'e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd'
TEST_HASH = '6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8'
SHAPE = (65, 10)
RATE = .025
OUTER_RATE = .025
ORACLE_STEPS = 48  # uncharged oracle continuation used only to build phi_star
STEP_COST = 3072  # example gradients per training step (two 1,536-example halves)
ORACLE = 'continuation'
ORACLE_CONST = 0.0


def _load(path, expected):
    raw_bytes = path.read_bytes()
    if sha256(raw_bytes).hexdigest() != expected:
        raise ValueError(f'unexpected digest for {path}')
    raw = np.loadtxt(path, delimiter=',', dtype=np.int32)
    x = np.column_stack([raw[:, :64] / 16., np.ones(len(raw))])
    y = np.eye(10)[raw[:, 64]]
    return x, y


class Digits:
    name = 'digits'
    step_unit = 'example_gradients'

    def __init__(self, score_split='validation'):
        x, y = _load(TRAIN, TRAIN_HASH)
        order = np.random.default_rng(15485863).permutation(len(x))
        self.train = (x[order[:3072]], y[order[:3072]])
        if score_split == 'validation':
            self.score_set = (x[order[3072:]], y[order[3072:]])
        elif score_split == 'test':
            self.score_set = _load(TEST, TEST_HASH)
        else:
            raise ValueError(score_split)
        self.calls = 0  # example gradients charged

    def _loss_grad(self, w, batch, charge=True):
        x, y = batch
        if charge:
            self.calls += len(x)
        logits = x @ w
        logits = logits - logits.max(axis=1, keepdims=True)
        exps = np.exp(logits)
        sums = exps.sum(axis=1, keepdims=True)
        loss = float(np.mean(np.log(sums[:, 0]) - (y * logits).sum(axis=1)))
        return loss, x.T @ (exps / sums - y) / len(x)

    def _half(self, rng):
        idx = rng.choice(len(self.train[0]), 1536, replace=False)
        return self.train[0][idx], self.train[1][idx]

    def _step(self, s, env, private, charge=True):
        # env draws the batch that trains the classifier; private draws the
        # proposer's probe batch for the hypergradient.
        w, phi, inner, outer = s
        a, b = self._half(env), self._half(private)
        _, g = self._loss_grad(w, a, charge)
        inner = .8 * inner + .2 * g
        delta = -RATE * np.exp(phi) * inner / max(np.sqrt(np.mean(inner * inner)), 1e-8)
        w = w + delta
        _, fut = self._loss_grad(w, b, charge)
        outer = .8 * outer + .2 * (fut * delta)
        # Identity proposer: the fixed improver of the v1 handwriting study.
        phi = np.clip(phi - OUTER_RATE * outer / max(np.sqrt(np.mean(outer * outer)), 1e-8), -1.5, 1.5)
        return (w, phi, inner, outer)

    # ---- interface used by fork4.py ----
    def init(self, unit_seed):
        rng = np.random.default_rng([unit_seed, 0])
        z = np.zeros(SHAPE)
        return (rng.normal(0., .01, SHAPE), z, z, z)

    def run(self, state, steps, env, private, pull=None, charge=True):
        """Continue `steps` training steps with the fixed proposer.

        env and private are seeds for the shared environment stream and the
        arm's own proposer stream.

        pull=(lam, phi_star) plants a real proposer gain: after each proposer
        update phi moves a fraction lam toward phi_star.
        """
        env, private = np.random.default_rng(env), np.random.default_rng(private)
        s = state
        for _ in range(steps):
            s = self._step(s, env, private, charge)
            if pull is not None:
                lam, phi_star = pull
                w, phi, inner, outer = s
                s = (w, phi + lam * (phi_star - phi), inner, outer)
        return s

    def reset_history(self, state):
        w, phi, inner, _ = state
        return (w, phi, inner, np.zeros(SHAPE))

    def oracle(self, parent, unit_seed):
        """phi_star: the rule after a long uncharged continuation from the parent."""
        if ORACLE == 'continuation':
            return self.run(parent, ORACLE_STEPS, [unit_seed, 98], [unit_seed, 99], charge=False)[1]
        return np.full(SHAPE, ORACLE_CONST)

    def score(self, state, unit_seed):
        return self._loss_grad(state[0], self.score_set, charge=False)[0]
