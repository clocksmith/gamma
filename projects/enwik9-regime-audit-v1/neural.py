"""V2 training with explicit diagnostic hidden widths and output ranks."""
import hashlib
import math
import struct
from array import array

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from labels import V2, digest
from ledger import NEURAL
from mapping import END, SPEC, learn, require

TRAIN = SPEC["train"]
BATCHES = 3907
PASSES = TRAIN["passesOverRawTrain"]


def events(ids, vocab=None):
    """Return [8 completed IDs, optional node index, target] for each decision."""
    tokens = torch.from_numpy(np.asarray(ids, dtype=np.int64))
    history = F.pad(tokens, (8, 0), value=-1).unfold(0, 9, 1)
    if vocab is None:
        return history, {}
    index = {prefix: i for i, prefix in enumerate(vocab.forks)}
    choices = [[(index[p], action) for p, action in path] for path in vocab.choices]
    records = array("i")
    for pos, token in enumerate(ids):
        for node, action in choices[token]:
            records.extend((pos, node, action))
    decisions = torch.frombuffer(records, dtype=torch.int32).reshape(-1, 3)
    result = torch.empty((len(decisions), 10), dtype=torch.long)
    for start in range(0, len(decisions), 65536):
        block = decisions[start:start+65536]
        out = result[start:start+len(block)]
        out[:, :8] = history[:, :8].index_select(0, block[:, 0])
        out[:, 8:] = block[:, 1:]
    return result, dict(tokens=len(ids), ambiguousEnds=int((result[:, -1] == END).sum()),
                        forced=sum(len(vocab.paths[i]) for i in ids)-len(result))


def lookup(table, ids):
    # No trainable PAD. ID 0 retains its own ordinary embedding.
    return table(ids.clamp_min(0)).masked_fill((ids < 0).unsqueeze(-1), 0).flatten(1)


class Model(nn.Module):
    def __init__(self, arm, h, rank, vocab=None):
        super().__init__()
        n, d, v = SPEC["models"][NEURAL[arm]]
        self.context = nn.Embedding(n, 16)
        self.prefix = None
        if arm == "mapped":
            self.prefix = nn.Embedding(END, 4)
            self.slots = torch.full((len(vocab.forks), 16), -1, dtype=torch.long)
            self.illegal = torch.ones((len(vocab.forks), v), dtype=torch.bool)
            for i, (prefix, legal) in enumerate(vocab.forks.items()):
                if prefix:
                    self.slots[i, :len(prefix)] = torch.tensor(prefix)
                self.illegal[i, list(legal)] = False
        self.first = nn.Linear(d, h)
        self.second = nn.Linear(h, rank) if rank else nn.Identity()
        self.head = nn.Linear(rank or h, v)

    def forward(self, batch):
        x = lookup(self.context, batch[:, :8])
        if self.prefix is not None:
            nodes = batch[:, 8]
            prefix = lookup(self.prefix, self.slots.index_select(0, nodes))
            x = torch.cat((x, prefix), 1)
        h = self.first(x).relu()
        projected = self.second(h)
        logits = self.head(projected)
        if self.prefix is not None:
            logits = logits.masked_fill(self.illegal.index_select(0, nodes), -torch.inf)
        return logits, h, projected


def batches(n, epoch):
    order = torch.randperm(n, generator=torch.Generator().manual_seed(TRAIN["seed"] + epoch))
    require(n >= BATCHES, "not enough targets")
    return torch.tensor_split(order, BATCHES)


def train_model(model, data):
    lr = TRAIN["lr"]
    opt = torch.optim.AdamW(model.parameters(), lr=lr["start"], betas=tuple(TRAIN["betas"]),
                            eps=TRAIN["eps"], weight_decay=TRAIN["weightDecay"])
    step = 0
    log = []
    for epoch in range(PASSES):
        for idx in batches(len(data), epoch):
            t = step / (PASSES * BATCHES - 1)
            opt.param_groups[0]["lr"] = lr["end"] + (lr["start"] - lr["end"]) * (
                1 + math.cos(math.pi * t)) / 2
            batch = data.index_select(0, idx)
            opt.zero_grad(set_to_none=True)
            logits, _, _ = model(batch)
            loss = F.cross_entropy(logits, batch[:, -1])
            loss.backward()
            opt.step()
            step += 1
        require(math.isfinite(loss.item()), "training diverged")
        log.append(dict(updates=step, lastBatchNats=loss.item()))
        print("updates", step, "last batch nats", loss.item(), flush=True)
    return log


def exponent(peak, limit):
    return math.ceil(math.log2(peak / limit)) if peak else 0


def quant(t, exp, dtype):
    x = t.detach().double().numpy() / (2.0 ** exp)
    q = np.copysign(np.floor(np.abs(x) + 0.5), x)
    if dtype == "i1":
        require(np.isfinite(q).all(), "nonfinite weight")
        q = np.clip(q, -127, 127)
    else:
        require(np.all((q >= -2**31) & (q < 2**31)), "bias overflow")
    return q.astype(dtype).tobytes()


@torch.no_grad()
def assets(model, data):
    peaks = [0.0, 0.0]
    for batch in data.split(2048):
        _, h, p = model(batch)
        for i, x in enumerate((h, p)):
            peaks[i] = max(peaks[i], x.abs().max().item())
    emb = [model.context.weight]
    if model.prefix is not None:
        emb.append(model.prefix.weight)
    ew = exponent(max(w.abs().max().item() for w in emb), 127)
    head = model.head.weight.double() / math.log(2)
    if isinstance(model.second, nn.Identity):
        e1, eo = [exponent(w.abs().max().item(), 127) for w in (model.first.weight, head)]
        eh = exponent(peaks[0], 32767)
        require(all(-62 <= e <= 62 for e in (ew, e1, eo, eh, ew+e1-eh, eh+eo+8)),
                "invalid scale")
        return {
            "weights": (quant(emb[0], ew, "i1") + quant(model.first.weight, e1, "i1")
                        + quant(head, eo, "i1")),
            "biases": (quant(model.first.bias, ew+e1, "<i4")
                       + quant(model.head.bias.double()/math.log(2), eh+eo, "<i4")),
            "scales": struct.pack("4b", ew, e1, eo, eh),
            "lut": struct.pack("<256I", *(math.floor(2**(24-i/256)+0.5) for i in range(256))),
        }
    matrices = [model.first.weight, model.second.weight, head]
    e1, e2, eo = [exponent(w.abs().max().item(), 127) for w in matrices]
    eh, ep = [exponent(p, 32767) for p in peaks]
    exps = [ew, e1, e2, eo, eh, ep]
    shifts = [ew+e1-eh, eh+e2-ep, ep+eo+8]
    require(all(-62 <= e <= 62 for e in exps+shifts), "invalid scale")
    biases = [model.first.bias, model.second.bias, model.head.bias.double()/math.log(2)]
    return {
        "weights": (b"".join(quant(w, ew, "i1") for w in emb)
                    + b"".join(quant(w, e, "i1") for w, e in zip(matrices, (e1,e2,eo)))),
        "biases": b"".join(quant(b, e, "<i4") for b, e in zip(biases, (ew+e1,eh+e2,ep+eo))),
        "scales": struct.pack("6b", *exps),
        "lut": struct.pack("<256I", *(math.floor(2**(24-i/256)+0.5) for i in range(256))),
    }


@torch.no_grad()
def tune_bits(model, data):
    losses = []
    ends = []
    for batch in data.split(2048):
        logits, _, _ = model(batch)
        loss = F.cross_entropy(logits.double(), batch[:, -1], reduction="none")
        losses.append(loss.sum().item())
        if model.prefix is not None:
            ends.append(loss[batch[:, -1] == END].sum().item())
    return math.fsum(losses)/math.log(2), math.fsum(ends)/math.log(2)


def run(arm, h, rank, train, tune, builder):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(TRAIN["seed"])
    regions, vocab = {}, None
    if arm == "C6":
        tr, tu = bytearray(train), bytearray(tune)
    else:
        vocab = learn(builder, train)
        tr, tu = vocab.tokenize(train), vocab.tokenize(tune)
        regions["B"] = vocab.regions["B"]
        if arm == "mapped":
            regions.update(vocab.regions)
    tree = vocab if arm == "mapped" else None
    data, train_counts = events(tr, tree)
    model = Model(arm, h, rank, tree)
    rows, d, v = SPEC["models"][NEURAL[arm]]
    per = d*h + (rank*(h+v) if rank else h*v)
    weights = rows*16 + (1280 if tree else 0) + per
    biases = h+rank+v
    parameters = sum(t.numel() for t in model.parameters())
    require(parameters == weights + biases, "parameter count")
    n = len(data)
    require(n == {"C6":2000000, "C7":832198, "mapped":1792265}[arm], "targets")
    print("start", arm, h, rank, n, per*n, flush=True)
    log = train_model(model, data)
    model.eval()
    nn_assets = assets(model, data)
    require(len(nn_assets["weights"]) == weights and len(nn_assets["biases"]) == 4*biases,
            "asset size")
    regions.update(nn_assets)
    del data
    probe, tune_counts = events(tu, tree)
    bits, end_bits = tune_bits(model, probe)
    state = hashlib.sha256()
    for t in model.parameters():
        state.update(t.detach().numpy().astype("<f4").tobytes())
    payload = math.ceil(bits/8)
    size = sum(map(len, regions.values()))
    neural_bytes = sum(map(len, nn_assets.values()))
    fixed = size+128
    limits = [(bar-fixed)//7 for bar in (2106070,1966964,2148191)]
    return dict(arm=arm, hidden=h, rank=rank, parameters=parameters, bits=bits, endBits=end_bits,
                payload=payload, framing=128, decoderSource=None, projected=7*payload+fixed,
                maxOrdinary=limits[0], maxHistory=limits[1], maxBuffered=limits[2],
                near=100*payload <= 105*limits[0], assetBytes=size, neuralBytes=neural_bytes,
                assets={k:dict(bytes=len(a),sha256=digest(a)) for k,a in regions.items()},
                fitsAssetCaps=neural_bytes <= 110592 and size <= 131072,
                floatParametersSha256=state.hexdigest(), epochs=log, trainTargets=n,
                tuneTargets=len(probe), trainCounts=train_counts, tuneCounts=tune_counts,
                forwardPerPass=n*per, trainingMACs=12*n*per, calibrationMACs=n*per,
                tuneMACs=len(probe)*per, torch=str(torch.__version__), numpy=np.__version__)


if __name__ == "__main__":
    import json
    import sys
    from pathlib import Path
    from mapping import inputs

    name, width, projection, path, dest = sys.argv[1:]
    out = Path(dest)
    require(V2.is_dir(), "v2")
    result = run(name, int(width), int(projection), *inputs(Path(path)), out.parent/"learn")
    with out.open("x") as file:
        json.dump(result, file, sort_keys=True)
