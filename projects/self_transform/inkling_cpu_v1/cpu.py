"""Short, unpadded, full-prefill CPU path for the pinned Inkling 2 Mini text model."""

import ctypes
import hashlib
import json
from pathlib import Path
import time
import torch as t

PIN = "ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17"
native = ctypes.CDLL("./expert.so").expert
native.argtypes = [ctypes.c_void_p] * 7 + [ctypes.c_int] * 5
native.restype = None
fp8 = t.arange(256, dtype=t.uint8).view(t.float8_e4m3fn).float()


def guard(gib):
    info = Path("/proc/meminfo").read_text().split("MemAvailable:")[1]
    if int(info.split()[0]) < gib * 1024**2:
        raise MemoryError("RAM headroom")
    assert t.get_default_device().type == "cpu"


def rms(x):
    return x * t.rsqrt(x.square().mean(-1, keepdim=True) + 1e-6)


def l2(x, limit=128**0.5 * 2):
    norm = x.norm(dim=-1, keepdim=True)
    return x * (limit / (norm + 1e-6)).clamp(max=1)


def mix(states, query):
    stack = rms(t.stack(states, 1))
    scores = (stack @ query.reshape(-1, 2304).T) / 48
    return t.bmm(scores.transpose(1, 2).softmax(-1), stack).unbind(1)


def conv(x, w, dynamic=None):
    out = x.clone()
    for i in range(min(len(x), 4)):
        coef = (
            w[:, 0, 3 - i]
            if dynamic is None
            else w[i] + dynamic[i:, :, i].repeat_interleave(128, 1)
        )
        out[i:] += x[: len(x) - i] * coef
    return out / (5**0.5 if dynamic is None else 3.0)


class Model:
    def __init__(self, path):
        guard(60)
        raw = (path / "manifest.json").read_bytes()
        assert hashlib.sha256(raw).hexdigest() == PIN
        m = json.loads(raw)
        verified = json.loads(Path("verified.json").read_text())
        assert (
            verified["sha"] == PIN
            and verified["blake3"]
            and verified["shards"] == len(m["shards"]) == 282
        )
        self.d = {}
        for key, meta in m["tensors"].items():
            dtype = {
                "F32": t.float32,
                "BF16": t.bfloat16,
                "U8": t.uint8,
                "F8_E4M3": t.uint8,
            }[meta["dtype"]]
            buf = t.empty(meta["size"], dtype=t.uint8)
            target = memoryview(buf.numpy())
            start = 0
            for span in meta.get("spans", [meta]):
                sh = m["shards"][span.get("shardIndex", span.get("shard"))]
                n = span["size"]
                with (path / sh["filename"]).open("rb") as f:
                    f.seek(span["offset"])
                    assert f.readinto(target[start : start + n]) == n
                start += n
            assert start == len(buf)
            w = buf.view(dtype).view(meta["shape"])
            self.d[key] = (
                w.float() if dtype == t.bfloat16 and w.numel() < 100_000_000 else w
            )
        self.layers = [
            {
                k[len(f"model.layers.{i}.") :]: v
                for k, v in self.d.items()
                if k.startswith(f"model.layers.{i}.")
            }
            for i in range(24)
        ]
        guard(32)

    def moe(self, x, w, i):
        scores = t.sigmoid(x @ w["mlp.gate.weight"].T)
        ids = t.argsort(
            scores + w["mlp.gate.e_score_correction_bias"], descending=True, stable=True
        )[:, :8].contiguous()
        prob = scores.gather(1, ids)
        weight = 8 * prob / prob.sum(1, keepdim=True)

        def mat(a, up):
            pre = "mlp.experts." + ("gate_up_proj" if up else "down_proj")
            outer = (
                w[pre + "_amax"] / w[pre + "_outer_scale_denominator"]
                if i < 20
                else fp8
            )
            out = t.empty(ids.numel(), 2304)
            assert a.is_contiguous() and a.dtype == t.float32
            data = w[pre]
            assert data.shape == (128, 2304, a.shape[-1] // (2 if i < 20 else 1))
            scale = w[pre + "_scale"]
            assert scale.shape == (128, 2304, a.shape[-1] // (16 if i < 20 else 32))
            native(
                *[q.data_ptr() for q in (out, a, ids, data, scale, fp8, outer)],
                ids.numel(),
                a.shape[-1],
                2304,
                int(up),
                int(i < 20),
            )
            return out

        both = mat(x.contiguous(), True)
        g, u = both[:, ::2], both[:, 1::2]
        h = 4 * (g / 4).tanh() * g.sigmoid() * 25 * (u / 25).tanh()
        return (
            mat(h.contiguous(), False).reshape(len(x), 8, 2304) * weight.unsqueeze(2)
        ).sum(1)

    def block(self, i, h, states, msg):
        w = self.layers[i]
        n = len(h)
        full = i % 6 == 5

        def gate(a, j):
            if msg is None:
                return a
            prefix = ("q", "k", "v", "mlp")[j] + "_message_gate."
            z = t.cat([rms(a), rms(msg[j])], 1) @ w[prefix + "down_proj.weight"].T
            f = z @ w[prefix + "forget_gate_proj.weight"].T
            m = z @ w[prefix + "message_gate_proj.weight"].T
            return (1 - f.tanh()) * a + m.tanh() * msg[j]

        inp = (
            mix(states + [h], w["attention_input.query"])
            if "attention_input.query" in w
            else (h,)
        )
        q, k, v = [
            rms(gate(inp[j if full else 0], j))
            * w[(a + "_" if full else "") + "input_layernorm.weight"]
            for j, a in enumerate("qkv")
        ]

        def att(key):
            return w["self_attn." + key]

        def kv(a, name):
            pre = name + "_proj."
            proj = a @ att(pre + "linear.weight").T
            if full:
                dyn = (a @ att(pre + "sconv.weight_proj.weight").T).view(n, 8, 4)
                y = conv(proj, att(pre + "sconv.static_weight"), dyn)
            else:
                y = conv(proj, att(pre + "sconv.conv1d.weight"))
            return y.view(n, 8, 128).repeat_interleave(3, 1)

        queries = l2(
            (q @ att("q_proj.linear.weight").T).view(n, 24, 128)
            * att("q_proj.norm.scale")
        )
        keys = l2(kv(k, "k"))
        vals = rms(kv(v, "v"))
        rel = "relative_position_bias."
        bias = l2(
            (q @ att(rel + "linear.weight").T).view(n, 24, 16)
            * att(rel + "norm.scale"),
            8,
        )
        dist = t.arange(n)[:, None] - t.arange(n)[None, :]
        scores = t.einsum("thd,shd->ths", queries, keys) / 128**0.5
        scores += t.einsum(
            "thd,dts->ths", bias, att(rel + "proj")[:, dist.clamp(min=0)]
        )
        scores.masked_fill_((dist < 0)[:, None, :], -t.inf)
        sink = q @ att("sink_proj.weight").T
        probs = t.cat([scores, sink.unsqueeze(-1)], 2).softmax(2)[:, :, :n]
        heads = t.einsum("ths,shd->thd", probs, vals).reshape(n, -1)
        attn = (heads * (q @ att("o_proj.gate_proj.weight").T).sigmoid()) @ att(
            "o_proj.linear.weight"
        ).T
        a = conv(attn, w["post_attention_convolution.conv1d.weight"])
        if i % 6 == 0:
            states.append(h)
        else:
            a += h
        z = gate(mix(states + [a], w["mlp_input.query"])[0], 3)
        norm = rms(z) * w["post_attention_layernorm.weight"]
        return a + conv(self.moe(norm, w, i), w["post_mlp_convolution.conv1d.weight"])

    def hidden(self, ids, progress=False):
        assert 0 < len(ids) <= 128
        m = self.d
        h = (
            rms(m["model.embed_tokens.weight"][ids].float())
            * m["model.embed_tokens.embed_norm.weight"]
        )
        states = []
        qm = m["model.message_input.qm_query"].view(12, 2, 2304)
        kv = m["model.message_input.kv_query"].view(12, 2, 2304)
        started = time.monotonic()
        for s, i in enumerate([*range(6), *list(range(6, 18)) * 3, *range(18, 24)]):
            if s == 6:
                anchor = (h, states.copy())
            if s in (18, 30):
                prev = states[len(anchor[1]) + 1 :] + [h]
                h, states = anchor[0], anchor[1].copy()
            msg = None
            if 18 <= s < 42:
                j = i - 6
                msg = mix(prev, t.cat([qm[j, :1], kv[j], qm[j, 1:]]))
            h = self.block(i, h, states, msg)
            if s % 6 == 5:
                guard(32)
                assert t.isfinite(h).all()
                if progress:
                    print(
                        "step", s + 1, round(time.monotonic() - started, 3), flush=True
                    )
        return (
            rms(mix(states + [h], m["model.final_input.query"])[0])
            * m["model.norm.weight"]
        )

    def logits(self, h):
        return t.cat(
            [
                30 * t.tanh((h @ chunk.float().T) / 30)
                for chunk in self.d["lm_head.weight"].split(4096)
            ],
            1,
        )
