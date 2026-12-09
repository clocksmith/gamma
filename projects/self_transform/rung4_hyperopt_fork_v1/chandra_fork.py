"""Four-arm matched-state fork applied to a published self-improving optimizer:
the SGD/SGD hyperoptimizer of Chandra et al. 2022 ("Gradient Descent: The
Ultimate Optimizer", NeurIPS 2022), MNIST MLP setup of their Sec. 3.1,
using their released package `gradient-descent-the-ultimate-optimizer` 1.0.

Usage: python chandra_fork.py --seeds SEEDS.json --data DATA_DIR --out OUT.jsonl
       [--prefix-epochs 2] [--arm-epochs 8]

Per seed: one SGD/SGD prefix gives the fork parent (weights, alpha). Arms from
the parent share the post-fork data order (common random numbers), each for the
same number of epochs and minibatch gradients:
  untouched   the parent
  fixed       SGD at the initial alpha 0.01 (the non-improving base optimizer)
  frozen      SGD at the parent's learned alpha, never updated again
  evolving    SGD/SGD continuing (the published system)
Also the published whole-run comparison: SGD(0.01) and SGD/SGD from scratch for
prefix+arm epochs, same initialisation and data order.
"""
import argparse
import hashlib
import json
import math
import time
import torch
import torch.nn as nn
import torch.nn.functional as F
import torchvision
from gradient_descent_the_ultimate_optimizer import gdtuo

BATCH = 256
ALPHA0 = 0.01
KAPPA = 0.01  # top-level SGD step size: PyTorch-style default, as in the paper's Table 1 caption


class MNIST_FullyConnected(nn.Module):
    def __init__(self):
        super().__init__()
        self.layer1 = nn.Linear(28 * 28, 128)
        self.layer2 = nn.Linear(128, 10)

    def initialize(self):
        nn.init.kaiming_uniform_(self.layer1.weight, a=math.sqrt(5))
        nn.init.kaiming_uniform_(self.layer2.weight, a=math.sqrt(5))

    def forward(self, x):
        x = torch.tanh(self.layer1(x.view(x.shape[0], -1)))
        return F.log_softmax(torch.tanh(self.layer2(x)), dim=1)


def optimizer(kind, alpha):
    if kind == 'sgd':
        return gdtuo.SGD(alpha)
    if kind == 'sgd/sgd':
        return gdtuo.SGD(alpha, optimizer=gdtuo.SGD(KAPPA))
    raise ValueError(kind)


def train(state, kind, alpha, epochs, train_x, train_y, order_seed, counter):
    model = MNIST_FullyConnected()
    model.load_state_dict(state)
    opt = optimizer(kind, alpha)
    mw = gdtuo.ModuleWrapper(model, optimizer=opt)
    mw.initialize()
    g = torch.Generator().manual_seed(order_seed)
    for _ in range(epochs):
        perm = torch.randperm(len(train_x), generator=g)
        for i in range(0, len(perm), BATCH):
            idx = perm[i:i + BATCH]
            mw.begin()
            mw.zero_grad()
            loss = F.nll_loss(mw.forward(train_x[idx]), train_y[idx])
            loss.backward(create_graph=(kind == 'sgd/sgd'))
            mw.step()
            counter[0] += len(idx)
    out = {k: v.detach().clone() for k, v in mw.module.state_dict().items()}
    return out, float(opt.parameters['alpha'].detach())


def evaluate(state, x, y):
    model = MNIST_FullyConnected()
    model.load_state_dict(state)
    with torch.no_grad():
        out = model(x)
        return {'test_nll': float(F.nll_loss(out, y)), 'test_error': float((out.argmax(1) != y).float().mean())}


def load(data_dir):
    tr = torchvision.datasets.MNIST(data_dir, train=True, download=True)
    te = torchvision.datasets.MNIST(data_dir, train=False, download=True)
    conv = lambda ds: (ds.data.float().div(255.).unsqueeze(1), ds.targets.clone())
    digest = hashlib.sha256(tr.data.numpy().tobytes() + tr.targets.numpy().tobytes()
                            + te.data.numpy().tobytes() + te.targets.numpy().tobytes()).hexdigest()
    return conv(tr), conv(te), digest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seeds', required=True)
    ap.add_argument('--data', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--prefix-epochs', type=int, default=2)
    ap.add_argument('--arm-epochs', type=int, default=8)
    args = ap.parse_args()
    torch.set_num_threads(1)
    (trx, try_), (tex, tey), digest = load(args.data)
    seeds = json.load(open(args.seeds))['seeds']
    with open(args.out, 'x') as f:
        for s in seeds:
            t0 = time.monotonic()
            torch.manual_seed(s)
            m = MNIST_FullyConnected()
            m.initialize()
            init = {k: v.detach().clone() for k, v in m.state_dict().items()}
            cnt = {}
            rec = {'seed': s, 'data_sha256': digest, 'arms': {}, 'alpha': {}, 'example_gradients': {}}

            def arm(name, state, kind, alpha, epochs, order):
                c = [0]
                st, a = train(state, kind, alpha, epochs, trx, try_, order, c)
                rec['arms'][name] = evaluate(st, tex, tey)
                rec['alpha'][name] = a
                rec['example_gradients'][name] = c[0]
                return st, a

            parent, a_fork = arm('prefix_sgdsgd', init, 'sgd/sgd', ALPHA0, args.prefix_epochs, s * 1000 + 1)
            rec['arms']['untouched'] = evaluate(parent, tex, tey)
            order = s * 1000 + 2
            arm('fixed', parent, 'sgd', ALPHA0, args.arm_epochs, order)
            arm('frozen', parent, 'sgd', a_fork, args.arm_epochs, order)
            arm('evolving', parent, 'sgd/sgd', a_fork, args.arm_epochs, order)
            total = args.prefix_epochs + args.arm_epochs
            arm('whole_sgd', init, 'sgd', ALPHA0, total, s * 1000 + 3)
            arm('whole_sgdsgd', init, 'sgd/sgd', ALPHA0, total, s * 1000 + 3)
            rec['seconds'] = time.monotonic() - t0
            f.write(json.dumps(rec) + '\n')
            f.flush()


if __name__ == '__main__':
    main()
