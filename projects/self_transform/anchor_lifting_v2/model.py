"""Offline Qwen3.5-0.8B CPU reference."""

import hashlib, json, os
from pathlib import Path
import gguf
import numpy as np
import torch as t
import torch.nn.functional as F
from tokenizers import Tokenizer

t.set_num_threads(3)
t.set_num_interop_threads(1)
t.set_grad_enabled(False)
ROOT = Path(
    os.environ.get(
        "QWEN_ROOT", Path.home() / ".reploid/weights/qwen-3-5-0-8b-q4k-ef16-af32-vf16"
    )
)
PIN = "cdda7ddc748f581e3c79b5067fc8647a20d43c7030644e0c48b1560a1ac30d7d"
TOKEN = "8fc3b6de02de5a8e21d3867aba335e2d9a3c2263201f55daaed1feab3541bea4"


def sha(x):
    return hashlib.sha256(x).hexdigest()


def load():
    raw = (ROOT / "manifest.json").read_bytes()
    assert sha(raw) == PIN and sha((ROOT / "tokenizer.json").read_bytes()) == TOKEN
    m = json.loads(raw)
    shards = []
    for s in m["shards"]:
        a = np.memmap(ROOT / s["filename"], mode="c", dtype="u1")
        assert len(a) == s["size"] and sha(a) == s["hash"]
        shards.append(a)
    w = {}
    for name, d in m["tensors"].items():
        if not name.startswith("model.language_model."):
            continue
        if "spans" in d:
            a = np.concatenate(
                [
                    shards[p["shardIndex"]][p["offset"] : p["offset"] + p["size"]]
                    for p in d["spans"]
                ]
            )
        else:
            a = shards[d["shard"]][d["offset"] : d["offset"] + d["size"]]
        assert len(a) == d["size"]
        if d["dtype"] == "Q4_K_M":
            arr = a.reshape(d["shape"][0], -1)
            v = t.empty(d["shape"])
            for j in range(0, len(arr), 2048):
                v[j : j + 2048] = t.from_numpy(
                    gguf.dequantize(arr[j : j + 2048], gguf.GGMLQuantizationType.Q4_K)
                )
        else:
            v = t.from_numpy(
                a.view({"F16": "<f2", "F32": "<f4"}[d["dtype"]]).reshape(d["shape"])
            )
            if "embed_tokens" not in name:
                v = v.float()
        w[name[21:]] = v
    return w


def rms(x):
    return x * t.rsqrt(x.square().mean(-1, keepdim=True) + 1e-6)


def rotate(z):
    f = t.arange(z.shape[1])[:, None] * 1e7 ** (-t.arange(32) / 32.0)
    u, v = z[..., :32], z[..., 32:64]
    return t.cat(
        (u * f.cos() - v * f.sin(), v * f.cos() + u * f.sin(), z[..., 64:]), -1
    )


def attention(x, p):
    n = len(x)
    q, g = F.linear(x, p["q_proj.weight"]).reshape(n, 8, 512).chunk(2, -1)
    k = F.linear(x, p["k_proj.weight"]).reshape(n, 2, 256)
    v = F.linear(x, p["v_proj.weight"]).reshape(n, 2, 256)
    q = rotate((rms(q) * (1 + p["q_norm.weight"])).transpose(0, 1))
    k = rotate((rms(k) * (1 + p["k_norm.weight"])).transpose(0, 1))
    y = F.scaled_dot_product_attention(
        q,
        k.repeat_interleave(4, 0),
        v.transpose(0, 1).repeat_interleave(4, 0),
        is_causal=True,
    )
    return F.linear(
        (y.transpose(0, 1) * g.sigmoid()).reshape(n, -1), p["o_proj.weight"]
    )


def linear(x, p):
    n = len(x)

    def proj(s):
        return F.linear(x, p["in_proj_" + s + ".weight"])

    z = proj("z").view(n, 16, 128)
    beta = proj("b").sigmoid()
    decay = (-p["A_log"].exp() * F.softplus(proj("a") + p["dt_bias"])).exp()
    a = F.pad(proj("qkv"), (0, 0, 3, 0))
    cov = (a.unfold(0, 4, 1) * p["conv1d.weight"][:, 0, :]).sum(-1)
    q, k, v = F.silu(cov).view(n, 3, 16, 128).unbind(1)

    def norm(u):
        return u * t.rsqrt(u.square().sum(-1, keepdim=True) + 1e-6)

    q, k = norm(q) * 128**-0.5, norm(k)
    state = t.zeros((16, 128, 128))
    out = []
    for i in range(n):
        state.mul_(decay[i, :, None, None])
        diff = v[i] - t.bmm(k[i, :, None, :], state).squeeze(1)
        state.addcmul_(k[i, :, :, None], (diff * beta[i, :, None])[:, None, :])
        out.append(t.bmm(q[i, :, None, :], state).squeeze(1))
    gated = rms(t.stack(out)) * p["norm.weight"] * F.silu(z)
    return F.linear(gated.view(n, -1), p["out_proj.weight"])


class Qwen:
    def __init__(self):
        w = load()
        self.tok = Tokenizer.from_file(str(ROOT / "tokenizer.json"))
        self.head = w["lm_head.weight"]
        self.gamma = 1 + w["norm.weight"]
        self.embed = w["embed_tokens.weight"]
        self.layers = []
        for i in range(24):
            pre = f"layers.{i}."
            p = {k[len(pre) :]: v for k, v in w.items() if k.startswith(pre)}
            typ = "self_attn." if i % 4 == 3 else "linear_attn."
            self.layers.append(
                (p, {k[len(typ) :]: v for k, v in p.items() if k.startswith(typ)})
            )
        self.calls = self.tokens = 0

    def ids(self, s):
        return self.tok.encode(s, add_special_tokens=False).ids

    def down(self, i):
        return self.layers[i][0]["mlp.down_proj.weight"]

    def prefix(self, ids, stop=23, all_rows=False):
        self.calls += 1
        self.tokens += len(ids)
        h = self.embed[list(ids)].float()
        for i, (p, a) in enumerate(self.layers):
            x = rms(h) * (1 + p["input_layernorm.weight"])
            h = h + (attention(x, a) if i % 4 == 3 else linear(x, a))
            x = rms(h) * (1 + p["post_attention_layernorm.weight"])
            key = F.silu(F.linear(x, p["mlp.gate_proj.weight"])) * F.linear(
                x, p["mlp.up_proj.weight"]
            )
            if i == stop:
                return (h, key) if all_rows else (h[-1].clone(), key[-1].clone())
            h = h + F.linear(key, self.down(i))
        raise ValueError(stop)

    def logits(self, h, k, weight=None):
        x = h + F.linear(k, self.down(23) if weight is None else weight)
        return F.linear(rms(x) * self.gamma, self.head)


if __name__ == "__main__":
    import time

    start = time.monotonic()
    m = Qwen()
    print("loaded", time.monotonic() - start)
    for s in [
        "The capital of France is",
        "The opposite of hot is",
        "1 + 1 =",
        "The capital of Italy is",
    ]:
        a = time.monotonic()
        z = m.logits(*m.prefix(m.ids(s)))
        print(
            s,
            z.topk(4).indices.tolist(),
            [m.tok.decode([i]) for i in z.topk(4).indices.tolist()],
            time.monotonic() - a,
        )
