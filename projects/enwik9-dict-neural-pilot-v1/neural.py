"""Float tune screen with serialized PTQ asset costs, never a neural bitstream."""
import hashlib
import math
import struct

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from contract import SPEC, learn, parse, require, row

E = SPEC["candidate"]["embedding"]
TRAIN = SPEC["train"]
BATCHES = 3907
PASSES = TRAIN["passesOverRawTrain"]


class Model(nn.Module):
    def __init__(self, v, length, hidden):
        super().__init__()
        self.embed = nn.Embedding(v, E)
        self.first = nn.Linear(length * E, hidden)
        self.second = nn.Linear(hidden, E)
        self.bias = nn.Parameter(torch.zeros(v))

    def forward(self, x):
        hidden = self.first(self.embed(x).flatten(1)).relu()
        projected = self.second(hidden)
        return F.linear(projected, self.embed.weight, self.bias), hidden, projected


def windows(ids, length):
    tokens = torch.from_numpy(np.asarray(ids, dtype=np.int64))
    return F.pad(tokens, (length, 0)).unfold(0, length + 1, 1)


def batches(n, epoch):
    order = torch.randperm(n, generator=torch.Generator().manual_seed(TRAIN["seed"] + epoch))
    require(n >= BATCHES, "not enough targets")
    return torch.tensor_split(order, BATCHES)


def train_model(model, data):
    lr = TRAIN["lr"]
    opt = torch.optim.AdamW(model.parameters(), lr=lr["start"], betas=tuple(TRAIN["betas"]),
                            eps=TRAIN["eps"], weight_decay=TRAIN["weightDecay"])
    step = 0
    for epoch in range(PASSES):
        for idx in batches(len(data), epoch):
            t = step / (PASSES * BATCHES - 1)
            opt.param_groups[0]["lr"] = lr["end"] + (lr["start"] - lr["end"]) * (
                1 + math.cos(math.pi * t)) / 2
            batch = data.index_select(0, idx)
            opt.zero_grad(set_to_none=True)
            logits, _, _ = model(batch[:, :-1])
            loss = F.cross_entropy(logits, batch[:, -1])
            loss.backward()
            opt.step()
            step += 1
        require(math.isfinite(loss.item()), "training diverged")
        print("updates", step, "last batch nats", loss.item(), flush=True)
    return step


def exponent(peak, limit):
    return math.ceil(math.log2(peak / limit)) if peak else 0


def quant(t, exp, dtype):
    x = t.detach().double().numpy() / (2.0 ** exp)
    q = np.copysign(np.floor(np.abs(x) + 0.5), x)
    if dtype == "i1":
        q = np.clip(q, -127, 127)
    else:
        require(np.all((q >= -2**31) & (q < 2**31)), "bias overflow")
    return q.astype(dtype).tobytes()


@torch.no_grad()
def assets(model, train):
    peaks = [0.0, 0.0]
    for batch in train.split(2048):
        _, h, p = model(batch[:, :-1])
        for i, x in enumerate((h, p)):
            peaks[i] = max(peaks[i], x.abs().max().item())
    weights = [m.weight for m in (model.embed, model.first, model.second)]
    ew, e1, e2 = [exponent(w.abs().max().item(), 127) for w in weights]
    eh, ep = [exponent(p, 32767) for p in peaks]
    biases = [model.first.bias, model.second.bias, model.bias]
    return {
        "weights": b"".join(quant(w, e, "i1") for w, e in zip(weights, (ew, e1, e2))),
        "biases": b"".join(quant(b, e, "<i4") for b, e in zip(biases, (ew+e1, eh+e2, ep+ew))),
        "scales": struct.pack("5b", ew, e1, e2, eh, ep),
        "lut": struct.pack("<256I", *(math.floor(2**(24-i/256) + 0.5) for i in range(256))),
    }


@torch.no_grad()
def tune_bits(model, tune):
    losses = []
    for batch in tune.split(2048):
        logits, _, _ = model(batch[:, :-1])
        losses.append(F.cross_entropy(logits.double(), batch[:, -1], reduction="sum").item())
    return math.fsum(losses) / math.log(2)


def run(config, train, tune, exe):
    arm, mode, v, length, hidden = config
    torch.set_num_threads(TRAIN["threads"])
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(TRAIN["seed"])
    regions = {}
    if arm == "candidate":
        regions["vocab"], words = learn(exe, train, mode, v)
        tr, tu = parse(train, words), parse(tune, words)
    else:
        tr, tu = bytearray(train), bytearray(tune)
    data = windows(tr, length)
    model = Model(v, length, hidden)
    steps = train_model(model, data)
    model.eval()
    regions.update(assets(model, data))
    bits = tune_bits(model, windows(tu, length))
    state = hashlib.sha256()
    for t in model.parameters():
        state.update(t.detach().numpy().astype("<f4").tobytes())
    return row(config, math.ceil(bits / 8), regions, bits=bits, updates=steps,
               floatParametersSha256=state.hexdigest(), trainTargets=len(tr),
               tuneTargets=len(tu), torch=str(torch.__version__), numpy=np.__version__)
