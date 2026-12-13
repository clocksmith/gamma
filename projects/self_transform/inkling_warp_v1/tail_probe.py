"""Training-only speed and local differential check. No evaluation questions."""

import hashlib, json, os, time
from pathlib import Path
import torch as t
import torch.nn.functional as F
from torch.autograd import forward_ad as ad
from tokenizers import Tokenizer

clock = time.perf_counter


def report(kind, **row):
    print(json.dumps(dict(kind=kind, **row), allow_nan=False), flush=True)


def library():
    # New instrumented class in memory. Leave the frozen CPU path untouched.
    src = Path("cpu.py").read_bytes()
    assert (
        hashlib.sha256(src).hexdigest()
        == "a97eed6e3bee787dc8ace9cc082d048de4ffb93e922fb47e375752eca5bbdccb"
    )
    assert (
        hashlib.sha256(Path("expert.c").read_bytes()).hexdigest()
        == "8ac16303f1b949b497c49dbd3150d45a569a0f9f44e9fa962895ff31c294e901"
    )
    code = src.decode().replace("len(ids) <= 128", "len(ids) <= 144")
    code = code.replace(
        "        attn = (heads *",
        """        if i==23:
            assert msg is None
            self.cut=(heads * (q @ att("o_proj.gate_proj.weight").T).sigmoid(),h,states.copy())
            return h
        attn = (heads *""",
    )
    code = code.replace(
        "        both = mat(x.contiguous(), True)",
        """        def dualmat(q,up):
            x,v=ad.unpack_dual(q)
            y=mat(x.contiguous(),up)
            if v is None:return y
            return ad.make_dual(y,mat(v.contiguous(),up))
        self.routes.append(ids.clone())
        both=dualmat(x,True)""",
    ).replace("mat(h.contiguous(), False)", "dualmat(h,False)")
    env = {"ad": ad}
    exec(compile(code, "instrumented_cpu.py", "exec"), env)
    return env["Model"], env["rms"], env["mix"], env["conv"]


def main():
    root = Path(os.environ["MODEL"])
    assert t.get_num_threads() == 6 and not t.is_grad_enabled()
    meta = json.loads((root / "manifest.json").read_text())
    assert '"slidingWindow": 1024' in json.dumps(meta)
    tok = Tokenizer.from_file(str(root / "tokenizer.json"))
    Model, rms, mix, conv = library()
    start = clock()
    m = Model(root)
    report(
        "load",
        seconds=clock() - start,
        torch=t.__version__,
        threads=t.get_num_threads(),
    )
    data = Path("strict-range-string/train.jsonl").read_bytes()
    assert (
        hashlib.sha256(data).hexdigest()
        == "17485252830f4cb7859f87345f66e0c7380001017bc61c9c6eaf3fad69beea26"
    )
    cache = []
    goals = []
    for row in data.splitlines()[:4]:
        sys, user, target = [a["content"] for a in json.loads(row)["messages"]]
        p = f"<|message_system|><|content_text|>{sys}<|end_message|><|message_system|><|content_text|>Thinking effort level: 0<|end_message|><|message_user|><|content_text|>{user}<|end_message|><|message_model|><|content_text|>"
        prefix = tok.encode(p).ids
        full = tok.encode(p + target).ids
        assert prefix == full[: len(prefix)]
        ids = full[len(prefix) :]
        n = len(ids)
        start = clock()
        m.routes = []
        m.hidden(full[:-1])
        k, h, states = m.cut
        # Two 4-tap causal convolutions require six earlier positions.
        cache.append(
            (
                k[-n - 6 :].clone(),
                h[-n - 6 :].clone(),
                [s[-n - 6 :].clone() for s in states],
                n,
            )
        )
        goals.append(ids)
        report("prefix", prompt=len(prefix), target=ids, seconds=clock() - start)
    w = m.layers[23]
    W = w["self_attn.o_proj.linear.weight"]
    out = m.d["lm_head.weight"]
    gamma = m.d["model.norm.weight"]
    y = t.tensor(sum(goals, []))

    def tail(weight):
        m.routes = []
        feats = []
        for k, h, states, n in cache:
            a = conv(k @ weight.T, w["post_attention_convolution.conv1d.weight"]) + h
            # Exclude the three warmup positions whose prior context was truncated.
            a = a[3:]
            blocks = [s[3:] for s in states]
            z = mix(blocks + [a], w["mlp_input.query"])[0]
            z = rms(z) * w["post_attention_layernorm.weight"]
            o = a + conv(m.moe(z, w, 23), w["post_mlp_convolution.conv1d.weight"])
            feats.append(
                (rms(mix(blocks + [o], m.d["model.final_input.query"])[0]) * gamma)[-n:]
            )
        return t.cat(feats)

    def execute(weight):
        start = clock()
        h = tail(weight)
        t1 = clock()
        z = m.logits(h)
        t2 = clock()
        loss = -z.log_softmax(-1)[t.arange(len(y)), y]
        t3 = clock()
        return (
            loss,
            z,
            t.cat(m.routes),
            dict(tail=t1 - start, head=t2 - t1, nll=t3 - t2, total=t3 - start),
        )

    loss, logits, ids, cold = execute(W)
    report(
        "warmup", timing=cold, loss=loss.mean().item(), rows=len(y), vocab=out.shape[0]
    )
    for i in range(3):
        _, _, r, times = execute(W)
        assert t.equal(r, ids)
        report("baseline", trial=i, timing=times)
    vectors = []
    offset = 0
    for k, h, states, n in cache:
        for j in [0, 1 + int(loss[offset + 1 : offset + n - 1].argmax()), n - 1]:
            r = offset + j
            other = logits[r].clone()
            other[y[r]] = -t.inf
            c = (
                (out[y[r]].float() - out[other.argmax()].float())
                * gamma
                * (1 + w["post_attention_convolution.conv1d.weight"][:, 0, -1])
            )
            vectors.append((c, k[j - n]))
        offset += n
    rng = t.Generator().manual_seed(1789368711)
    for arm in ["anchor", "seed"]:
        uv = [t.stack(v) for v in zip(*vectors)]
        if arm == "seed":
            uv = [t.randn(v.shape, generator=rng) for v in uv]
        u, v = [F.normalize(q) for q in uv]
        d = u.T @ v
        d /= d.norm()
        with ad.dual_level():
            L, _, base_routes, times = execute(ad.make_dual(W, d))
            val, grad = ad.unpack_dual(L.mean())
            assert (
                t.equal(ids, base_routes)
                and t.isfinite(grad)
                and t.isclose(val, loss.mean(), atol=1e-5)
            )
            slope = grad.item()
            report("jvp", arm=arm, timing=times, loss=val.item(), slope=slope)
        for s in [-0.001, 0.001] + [
            (-1 if slope > 0 else 1) * r for r in [0.015625, 0.0625, 0.25, 1, 4]
        ]:
            L, _, new, times = execute(W + s * d)
            changed = (ids.sort(-1).values != new.sort(-1).values).any(-1).sum().item()
            report(
                "finite",
                arm=arm,
                step=s,
                changed_routes=changed,
                positions=len(ids),
                loss=L.mean().item(),
                timing=times,
            )
    report("done", calls=20, cloud=0)


if __name__ == "__main__":
    assert __debug__
    with t.no_grad():
        main()
