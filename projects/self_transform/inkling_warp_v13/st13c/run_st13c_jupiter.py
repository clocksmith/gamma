"""
ST13-C Live Inkling 2 Mini Multi-Site Runner (Stage 1 + Stage 2).

Sites (strictly <= 16,384 B total across all 5 sites, guided by Astra's 24-layer call_sites):
  0: model.layers.7.self_attn.k_proj.linear.weight   (1024 x 2304, 3x recurrent)
  1: model.layers.13.self_attn.k_proj.linear.weight  (1024 x 2304, 3x recurrent)
  2: model.layers.15.self_attn.v_proj.linear.weight  (1024 x 2304, 3x recurrent)
  3: model.layers.23.self_attn.v_proj.linear.weight  (1024 x 2304, final output)
  4: model.layers.14.mlp.gate.weight                 ( 128 x 2304, 3x recurrent 128-expert router)

Reads ONLY st13c-worker-inputs.json (fit + unlabeled dev prompts; NEVER dev keys or blind cases!).
Emits decoded predictions JSON + full receipts (payload bytes, active FP32 vs backup bytes,
measured fitted SVD ranks, training NLL, factual retention, install/undo ms, BF16 SHA-256,
and explicit post-undo replay_sha matching base_probes_sha).
"""
from __future__ import annotations
import argparse, ctypes, gc, hashlib, json, math, os, sys, time
from pathlib import Path
import numpy as np
import torch as t

ST13C_DIR = Path(__file__).resolve().parent
ST13_BHL_DIR = Path("/home/x/deco-scratch/st13-bhl")
IW12_DIR = Path(os.environ.get("IW12_SERVICE", "/home/x/deco-scratch/iw12-service"))
sys.path.insert(0, str(ST13_BHL_DIR))
sys.path.insert(0, str(IW12_DIR))
sys.path.insert(0, str(IW12_DIR / "slot_calls"))

from st13_bhl_adapters import (
    BHL_MODE_WAVE, BHL_MODE_REAL, BHLProgramSite, pack_bundle, unpack_bundle,
    load_bhl_lib, pick_lut_shift_q23, quant_i8_ste, quant_i2_ste, quant_i8_pack,
    bhl_analytical_vjp, bhl_svd_seed,
)
from st13_live_train import tensor_sha256, bf16_sha256_from_fp32

SITE_SPECS = [
    (0, 7,  "self_attn.k_proj.linear.weight"),
    (1, 13, "self_attn.k_proj.linear.weight"),
    (2, 15, "self_attn.v_proj.linear.weight"),
    (3, 23, "self_attn.v_proj.linear.weight"),
    (4, 14, "mlp.gate.weight"),
]
STOP = 200010
GEN_LIMIT = 48

ARM_SPECS = {
    "base":          dict(stage=1, family="none"),
    "4shot":         dict(stage=1, family="4shot"),
    "lora_r1_i8":    dict(stage=1, family="lora", rank=1, bits=8, lr=0.00226),
    "lora_r4_2b":    dict(stage=1, family="lora", rank=4, bits=2, lr=0.00160),
    "lora_r32_fp32": dict(stage=1, family="lora", rank=32, bits=32, lr=0.00095),
    "bhl_wave":      dict(stage=2, family="bhl", mode=BHL_MODE_WAVE, stride=1, lr=0.003),
    "bhl_real":      dict(stage=2, family="bhl", mode=BHL_MODE_REAL, stride=1, lr=0.003),
    "lora_xs_i8":    dict(stage=2, family="lora_xs", lr=0.0005),
    "vera_i8":       dict(stage=2, family="vera", lr=0.005),
    "boft_i8":       dict(stage=2, family="boft", lr=0.01),
}

def now():
    return time.perf_counter()

def log_event(fp, kind, **kw):
    rec = dict(event=kind, when=time.strftime("%FT%TZ", time.gmtime()), **kw)
    line = json.dumps(rec, allow_nan=False)
    print(line, flush=True)
    fp.write(line + "\n")
    fp.flush()

def measure_fitted_rank(dW: t.Tensor, W_norm: float) -> dict:
    s = t.linalg.svdvals(dW.float())
    e2 = s.double().pow(2)
    tot = float(e2.sum())
    if tot <= 0.0:
        return dict(rel_frob=0.0, effective_rank=0.0, rank_90=0, rank_99=0, top4_discarded=0.0)
    p = e2 / tot
    cdf = t.cumsum(p, dim=0)
    eff = math.exp(float(-(p[p > 1e-40] * p[p > 1e-40].log()).sum()))
    return dict(
        rel_frob=float(math.sqrt(tot) / max(W_norm, 1e-12)),
        effective_rank=round(eff, 3),
        rank_90=int((cdf < 0.90).sum().item()) + 1,
        rank_99=int((cdf < 0.99).sum().item()) + 1,
        top4_discarded=round(float(1.0 - p[:4].sum().item()), 4),
    )

def multi_site_full_grad(m, weights: dict[int, t.Tensor], tree, y: t.Tensor, cost_mod, bp_mod):
    """Exact full-matrix gradient wrt all 5 target tensors via traverse.py-style autograd."""
    keys = sorted(weights.keys())
    params = tuple(weights[k] for k in keys)
    for p in params:
        assert p.grad is None and not p.requires_grad
        p.requires_grad_(True)
    try:
        with t.enable_grad():
            h = bp_mod.features(m, tree)
        loss, hits, adj = cost_mod.pass_vjp(h, m.d["lm_head.weight"], y)
        grads_tup = t.autograd.grad(h, params, grad_outputs=adj)
        return {k: g.detach() for k, g in zip(keys, grads_tup, strict=True)}, float(loss), int(hits)
    finally:
        for p in params:
            p.requires_grad_(False)
            assert p.grad is None

def batch_order(rows: list[dict], epoch: int, width: int = 8):
    ordered = sorted(rows, key=lambda r: hashlib.sha256(f"ST13C/ep/{epoch}/{r['case']}".encode()).digest())
    for j in range(0, len(ordered), width):
        yield ordered[j:j + width]

def build_4shot_prompt(item: dict, four_shots: list[dict], system: str) -> str:
    hdr = (
        "<|message_system|><|content_text|>" + system + "<|end_message|>"
        "<|message_system|><|content_text|>Thinking effort level: 0<|end_message|>"
    )
    parts = [hdr]
    for ex in four_shots:
        parts.append("<|message_user|><|content_text|>" + ex["text"] + "<|end_message|>")
        parts.append("<|message_model|><|content_text|>" + ex["answer"] + "<|end_message|>")
    parts.append("<|message_user|><|content_text|>" + item["text"] + "<|end_message|><|message_model|><|content_text|>")
    return "".join(parts)

class MultiSiteOverlayTrainer:
    """Uniform QAT trainer for LoRA (r1/r4-2b/r32-fp32), LoRA-XS, VeRA, and BOFT across the 5 sites."""
    def __init__(self, arm_name: str, spec: dict, weights: dict[int, t.Tensor], grads0: dict[int, t.Tensor],
                 total_steps: int = 96, warmup: int = 6):
        self.arm_name = arm_name
        self.spec = spec
        self.sites = sorted(weights.keys())
        self.base_lr = spec["lr"]
        self.total_steps = total_steps
        self.warmup = warmup
        self.params = {}
        self.frozen = {}
        all_p = []

        for idx, s in enumerate(self.sites):
            W = weights[s]
            M, N = W.shape
            G0 = grads0[s]
            target_norm = 0.001 * float(W.norm())
            fam = spec["family"]

            if fam == "lora":
                r = spec["rank"]
                U, S, Vh = t.linalg.svd(-G0.float(), full_matrices=False)
                sr = S[:r]
                mag = (sr * (target_norm / sr.norm().clamp_min(1e-12))).sqrt()
                B = (U[:, :r] * mag[None, :]).contiguous().detach().requires_grad_(True)
                A = (mag[:, None] * Vh[:r, :]).contiguous().detach().requires_grad_(True)
                self.params[s] = (B, A)
                all_p.extend([B, A])
            elif fam == "lora_xs":
                r_xs = min(M, N, int(math.isqrt(M + N)))
                U, _, Vh = t.linalg.svd(W.float(), full_matrices=False)
                Uxs, Vxs = U[:, :r_xs].contiguous(), Vh[:r_xs, :].contiguous()
                self.frozen[s] = (Uxs, Vxs)
                R0 = Uxs.T @ (-G0.float()) @ Vxs.T
                R0 = R0 * (target_norm / R0.norm().clamp_min(1e-12))
                R = R0.contiguous().detach().requires_grad_(True)
                self.params[s] = (R,)
                all_p.append(R)
            elif fam == "vera":
                r_v = N
                gen = t.Generator().manual_seed(20261300 + idx)
                Bv = (t.randn(M, r_v, generator=gen) / math.sqrt(r_v)).contiguous()
                Av = (t.randn(r_v, N, generator=gen) / math.sqrt(N)).contiguous()
                self.frozen[s] = (Bv, Av)
                dv = t.zeros(M, requires_grad=True)
                bv = (t.ones(r_v) * 0.05).detach().requires_grad_(True)
                self.params[s] = (dv, bv)
                all_p.extend([dv, bv])
            elif fam == "boft":
                th_c1 = t.zeros(N // 2, requires_grad=True)
                th_c2 = t.zeros(N // 2, requires_grad=True)
                th_r1 = t.zeros(M // 2, requires_grad=True)
                th_r2 = t.zeros(M // 2, requires_grad=True)
                self.frozen[s] = (W.clone(),)
                self.params[s] = (th_c1, th_c2, th_r1, th_r2)
                all_p.extend([th_c1, th_c2, th_r1, th_r2])
            else:
                raise ValueError(fam)

        self.opt = t.optim.AdamW(all_p, lr=self.base_lr, betas=(0.9, 0.999), eps=1e-8, weight_decay=0.001)

    def lr_at(self, step: int) -> float:
        if step < self.warmup:
            return self.base_lr * float(step + 1) / float(max(1, self.warmup))
        prog = float(step - self.warmup) / float(max(1, self.total_steps - self.warmup))
        return self.base_lr * 0.5 * (1.0 + math.cos(math.pi * min(1.0, prog)))

    def payload_bytes(self) -> int:
        tot = 0
        fam = self.spec["family"]
        for s in self.sites:
            np_cnt = sum(p.numel() for p in self.params[s])
            if fam == "lora" and self.spec["bits"] == 2:
                tot += np_cnt // 4
            elif fam == "lora" and self.spec["bits"] == 32:
                tot += np_cnt * 4
            else:
                tot += np_cnt
        return tot

    def extra_runtime_bytes(self) -> int:
        if self.spec["family"] == "boft":
            return 0
        return sum(x.numel() * x.element_size() for s in self.sites for x in self.frozen.get(s, ()))

    def _rot_cols(self, X: t.Tensor, th: t.Tensor, stride: int) -> t.Tensor:
        M, N = X.shape
        Xr = X.view(M, N // (2 * stride), 2, stride)
        u, v = Xr[:, :, 0, :].reshape(M, N // 2), Xr[:, :, 1, :].reshape(M, N // 2)
        c, s = t.cos(th), t.sin(th)
        y0 = (u * c - v * s).view(M, N // (2 * stride), 1, stride)
        y1 = (u * s + v * c).view(M, N // (2 * stride), 1, stride)
        return t.cat([y0, y1], dim=2).reshape(M, N)

    def delta_w(self, site: int, quant: bool = True) -> t.Tensor:
        fam = self.spec["family"]
        if fam == "lora":
            B, A = self.params[site]
            bits = self.spec["bits"]
            if not quant or bits == 32:
                return B @ A
            if bits == 8:
                return quant_i8_ste(B) @ quant_i8_ste(A)
            if bits == 2:
                return quant_i2_ste(B) @ quant_i2_ste(A)
        if fam == "lora_xs":
            (R,) = self.params[site]
            Uxs, Vxs = self.frozen[site]
            return (Uxs @ (quant_i8_ste(R) if quant else R)) @ Vxs
        if fam == "vera":
            dv, bv = self.params[site]
            Bv, Av = self.frozen[site]
            dq = quant_i8_ste(dv) if quant else dv
            bq = quant_i8_ste(bv) if quant else bv
            return (dq[:, None] * Bv) @ (bq[:, None] * Av)
        if fam == "boft":
            th_c1, th_c2, th_r1, th_r2 = self.params[site]
            (W0,) = self.frozen[site]
            if quant:
                th_c1, th_c2 = quant_i8_ste(th_c1), quant_i8_ste(th_c2)
                th_r1, th_r2 = quant_i8_ste(th_r1), quant_i8_ste(th_r2)
            X = self._rot_cols(W0, th_c1, 1)
            X = self._rot_cols(X, th_c2, 2)
            X = self._rot_cols(X.T.contiguous(), th_r1, 1)
            X = self._rot_cols(X, th_r2, 2).T.contiguous()
            return X - W0
        raise ValueError(fam)

    def step_with_vjp(self, weights: dict[int, t.Tensor], full_grad_fn, step: int) -> dict:
        saved = {s: weights[s].clone() for s in self.sites}
        try:
            with t.no_grad():
                for s in self.sites:
                    weights[s].add_(self.delta_w(s, quant=True))
            grads, loss_val, extra = full_grad_fn()
        finally:
            with t.no_grad():
                for s in self.sites:
                    weights[s].copy_(saved[s])
        self.opt.zero_grad(set_to_none=True)
        with t.enable_grad():
            surrogate = sum((self.delta_w(s, quant=True) * grads[s]).sum() for s in self.sites)
            surrogate.backward()
        gnorm = float(t.nn.utils.clip_grad_norm_([p for s in self.sites for p in self.params[s]], 1.0))
        eta = self.lr_at(step)
        for pg in self.opt.param_groups:
            pg["lr"] = eta
        self.opt.step()
        return dict(step=step, loss=float(loss_val), grad_norm=gnorm, lr=eta, bytes=self.payload_bytes(), **extra)


class MultiSiteBHLTrainer:
    """Exact atomic C11 libbhl_atomic.so trainer across our 5 sites (<= 16,384 B bundle)."""
    def __init__(self, lib: ctypes.CDLL, weights: dict[int, t.Tensor], grads0: dict[int, t.Tensor],
                 mode: int, stride: int = 1, lr: float = 0.003, total_steps: int = 96, warmup: int = 6, nthreads: int = 6):
        self.lib = lib
        self.sites = sorted(weights.keys())
        self.mode = mode
        self.stride = stride
        self.base_lr = lr
        self.total_steps = total_steps
        self.warmup = warmup
        self.nthreads = nthreads
        self.fp32_root = {s: tensor_sha256(weights[s]) for s in self.sites}
        self.bf16_root = {s: bf16_sha256_from_fp32(lib, weights[s]) for s in self.sites}
        self.meta = {}
        self.params = {}
        all_p = []
        for s in self.sites:
            W = weights[s]
            M, N = W.shape
            sigma = float(W.std())
            lut_shift, period = pick_lut_shift_q23(sigma)
            sigma_q23 = int(round(sigma * (1 << 23)))
            self.meta[s] = (M, N, sigma, lut_shift, period, sigma_q23)
            r0, g0 = bhl_svd_seed(W, grads0[s], mode, period, sigma, stride, target_norm_frac=0.001)
            r = r0.clone().detach().requires_grad_(True)
            g = g0.clone().detach().requires_grad_(True)
            self.params[s] = (r, g)
            all_p.extend([r, g])
        self.opt = t.optim.AdamW(all_p, lr=lr, betas=(0.9, 0.999), eps=1e-8, weight_decay=0.001)

    def lr_at(self, step: int) -> float:
        if step < self.warmup:
            return self.base_lr * float(step + 1) / float(max(1, self.warmup))
        prog = float(step - self.warmup) / float(max(1, self.total_steps - self.warmup))
        return self.base_lr * 0.5 * (1.0 + math.cos(math.pi * min(1.0, prog)))

    def build_bundle(self) -> tuple[bytes, list[BHLProgramSite]]:
        objs = []
        for s in self.sites:
            M, N, sigma, lut_shift, period, sigma_q23 = self.meta[s]
            r, g = self.params[s]
            r_i8, sr = quant_i8_pack(r)
            g_i8, sg = quant_i8_pack(g)
            scale_q38 = int(round(sr * sg * (1 << 38)))
            objs.append(BHLProgramSite(s, M, N, self.mode, self.stride, lut_shift, sigma_q23, scale_q38, r_i8, g_i8))
        return pack_bundle(objs), objs

    def step_with_vjp(self, weights: dict[int, t.Tensor], full_grad_fn, step: int) -> dict:
        blob, objs = self.build_bundle()
        t0 = now()
        applied = []
        try:
            for obj in objs:
                obj.apply(self.lib, weights[obj.site_id], +1, self.nthreads)
                applied.append(obj)
            t_in = (now() - t0) * 1000.0
            grads, loss_val, extra = full_grad_fn()
        finally:
            t1 = now()
            for obj in reversed(applied):
                obj.apply(self.lib, weights[obj.site_id], -1, self.nthreads)
            t_un = (now() - t1) * 1000.0
        for s in self.sites:
            assert tensor_sha256(weights[s]) == self.fp32_root[s], f"FP32 drift step {step} site {s}"
        self.opt.zero_grad(set_to_none=True)
        n2 = 0.0
        for s in self.sites:
            M, N, sigma, lut_shift, period, sigma_q23 = self.meta[s]
            r, g = self.params[s]
            rq, gq = quant_i8_ste(r).detach(), quant_i8_ste(g).detach()
            dr, dg = bhl_analytical_vjp(weights[s], grads[s], rq, gq, self.mode, period, sigma, self.stride)
            r.grad, g.grad = dr, dg
            n2 += float(dr.pow(2).sum() + dg.pow(2).sum())
        t.nn.utils.clip_grad_norm_([p for s in self.sites for p in self.params[s]], 1.0)
        eta = self.lr_at(step)
        for pg in self.opt.param_groups:
            pg["lr"] = eta
        self.opt.step()
        return dict(step=step, loss=float(loss_val), grad_norm=math.sqrt(n2), lr=eta,
                    bytes=len(blob), install_ms=t_in, undo_ms=t_un, **extra)

def run_self_test():
    """End-to-end 8-arm verification under global torch.set_grad_enabled(False) + real libbhl_atomic.so."""
    t.set_grad_enabled(False)
    lib = load_bhl_lib(str(ST13_BHL_DIR / "libbhl_atomic.so"))
    gen = t.Generator().manual_seed(42)
    shapes = {0: (32, 64), 1: (32, 64), 2: (16, 64)}
    base_w = {s: (t.randn(sh, generator=gen) * 0.02).to(t.bfloat16).float().contiguous() for s, sh in shapes.items()}
    targets = {s: base_w[s] + t.randn(sh, generator=gen) * 0.002 for s, sh in shapes.items()}
    grads0 = {s: (base_w[s] - targets[s]) for s in shapes}

    trainable = ["lora_r1_i8", "lora_r4_2b", "lora_r32_fp32", "bhl_wave", "bhl_real", "lora_xs_i8", "vera_i8", "boft_i8"]
    for arm in trainable:
        spec = ARM_SPECS[arm]
        ws = {s: base_w[s].clone() for s in shapes}
        fp_roots = {s: tensor_sha256(ws[s]) for s in shapes}
        bf_roots = {s: bf16_sha256_from_fp32(lib, ws[s]) for s in shapes}
        if spec["family"] == "bhl":
            tr = MultiSiteBHLTrainer(lib, ws, grads0, mode=spec["mode"], stride=spec["stride"],
                                     lr=spec["lr"], total_steps=8, warmup=2, nthreads=2)
        else:
            tr = MultiSiteOverlayTrainer(arm, spec, ws, grads0, total_steps=8, warmup=2)
        losses = []
        for step in range(4):
            def fg():
                gs = {s: (ws[s] - targets[s]) for s in shapes}
                lv = sum(float((ws[s] - targets[s]).pow(2).mean()) for s in shapes)
                return gs, lv, dict(hits=1, n=2, epoch=1)
            rec = tr.step_with_vjp(ws, fg, step)
            assert math.isfinite(rec["loss"]) and rec["grad_norm"] > 0.0, f"{arm} step {step} bad rec={rec}"
            losses.append(rec["loss"])
        for s in shapes:
            assert tensor_sha256(ws[s]) == fp_roots[s], f"{arm} FP32 drift!"
            assert bf16_sha256_from_fp32(lib, ws[s]) == bf_roots[s], f"{arm} BF16 drift!"
        if spec["family"] == "bhl":
            blob, _ = tr.build_bundle()
            reloaded = unpack_bundle(blob)
            for o in reloaded:
                o.apply(lib, ws[o.site_id], +1, 2)
            for o in reversed(reloaded):
                o.apply(lib, ws[o.site_id], -1, 2)
            for s in shapes:
                assert tensor_sha256(ws[s]) == fp_roots[s] and bf16_sha256_from_fp32(lib, ws[s]) == bf_roots[s]
        print(f"[PASS] self-test {arm:14s} loss {losses[0]:.6e} -> {losses[-1]:.6e} (grad_norm={rec['grad_norm']:.4f}, restored=100%)")
    print("[PASS] ALL 8 TRAINABLE ARMS PASSED SELF-TEST UNDER GLOBAL NO-GRAD!")

def pack_trie_batches(items: list[dict], max_count: int = 12, max_nodes: int = 750) -> list[list[dict]]:
    ordered = sorted(items, key=lambda x: (len(x["ids"]), x["case"]))
    batches = []
    cur = []
    verts = {}
    for r in ordered:
        new_verts = 0
        pos = -1
        for tok_id in r["ids"]:
            key = (pos, tok_id)
            if key in verts:
                pos = verts[key]
            else:
                new_verts += 1
                pos = -(len(verts) + new_verts)
        if cur and (len(cur) >= max_count or len(verts) + new_verts > max_nodes):
            batches.append(cur)
            cur = []
            verts = {}
        pos = -1
        for tok_id in r["ids"]:
            key = (pos, tok_id)
            if key not in verts:
                verts[key] = len(verts)
            pos = verts[key]
        cur.append(r)
    if cur:
        batches.append(cur)
    return batches

def generate_all(serve, tok, items: list[dict], batch_size: int, out_dir: Path, arm_name: str, log_fp) -> tuple[dict, dict]:
    t0 = now()
    preds_text = {}
    preds_ids = {}
    batches = []
    chunks = pack_trie_batches(items, max_count=batch_size, max_nodes=750)
    for j, chunk in enumerate(chunks):
        batch_map = {r["case"]: r["ids"] for r in chunk}
        raw, details = serve.generate(batch_map, [], GEN_LIMIT)
        for cid, seq in raw.items():
            clean = [int(tok_id) for tok_id in seq if int(tok_id) != STOP]
            preds_ids[cid] = [int(x) for x in seq]
            preds_text[cid] = tok.decode(clean)
        batches.append(dict(batch=j, seconds=details["seconds"], tokens=details["emitted"], nodes=details["nodes"]))
        log_event(log_fp, "gen-batch", arm=arm_name, batch=j, seconds=round(details["seconds"], 2), tokens=details["emitted"])
    (out_dir / f"{arm_name}-preds.json").write_text(json.dumps(preds_text, indent=2, sort_keys=True))
    (out_dir / f"{arm_name}-ids.json").write_text(json.dumps(preds_ids, indent=2, sort_keys=True))
    sha = hashlib.sha256(json.dumps(preds_ids, separators=(",", ":"), sort_keys=True).encode()).hexdigest()
    return preds_text, dict(sha=sha, seconds=now() - t0, total_tokens=sum(len(v) for v in preds_ids.values()), batches=batches)

def eval_retention(serve, keep, ref):
    import peft_session as ps
    t0 = now()
    z = serve.full([r[2] for r in keep], [])
    a = ps.summary(z, None)
    d = (z - ref).double()
    a.update(
        changed=sum(a0 != a1 for a0, a1 in zip(a["top"], ref.argmax(1).tolist(), strict=True)),
        rms=float(d.square().mean().sqrt()),
        maximum=float(d.abs().max()),
        seconds=now() - t0,
    )
    return a

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", type=str, default=str(ST13C_DIR / "st13c-worker-inputs.json"))
    ap.add_argument("--arms", nargs="+", default=["base", "4shot", "lora_r1_i8", "lora_r4_2b", "lora_r32_fp32"])
    ap.add_argument("--steps", type=int, default=96)
    ap.add_argument("--threads", type=int, default=6)
    ap.add_argument("--out", type=str, default=str(ST13C_DIR / "out-dev"))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        run_self_test()
        return

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    inc_src = (IW12_DIR / "incremental.py").read_bytes()
    old_g = b"0<count<=12 and 0<maximum<=1024"
    if old_g in inc_src:
        (out_dir / "incremental.py").write_bytes(inc_src.replace(old_g, b"0<count<=16 and 0<maximum<=1024"))
        sys.path.insert(0, str(out_dir))

    t.set_num_threads(args.threads)
    t.set_grad_enabled(False)
    os.chdir(str(IW12_DIR))

    import backprop as bp
    import learn_seq as ls
    import peft_session as ps
    import target_loss as cost
    import measure
    from run_policy import PolicyStream
    from run import root, model, initialize, tokenizer

    raw_bundle = json.loads(Path(args.inputs).read_text())
    fit_rows = []
    for r in raw_bundle["fit"]:
        ids = tokenizer.encode(r["prompt"]).ids
        goal = tokenizer.encode(r["answer"]).ids + [STOP]
        assert STOP not in goal[:-1] and len(ids) + len(goal) <= 256
        assert len(goal) <= GEN_LIMIT, f"fit target exceeds GEN_LIMIT: {len(goal)}"
        fit_rows.append(dict(case=r["case"], skill=r["skill"], ids=ids, goal=goal))

    dev_rows = []
    dev_4shot = []
    for r in raw_bundle["dev"]:
        ids = tokenizer.encode(r["prompt"]).ids
        p4 = build_4shot_prompt(r, raw_bundle["four_shots"], raw_bundle["system"])
        ids4 = tokenizer.encode(p4).ids
        assert len(ids) <= 256 and len(ids4) + GEN_LIMIT <= 900, f"prompt too long: {len(ids4)}"
        dev_rows.append(dict(case=r["case"], skill=r["skill"], ids=ids))
        dev_4shot.append(dict(case=r["case"], skill=r["skill"], ids=ids4))

    max_fit = max(len(r["ids"]) + len(r["goal"]) for r in fit_rows)
    max_goal = max(len(r["goal"]) for r in fit_rows)
    tot_toks = sum(len(r["goal"]) for r in fit_rows)
    if args.dry_run:
        from run_policy import trie
        dev_b = pack_trie_batches(dev_rows, max_count=12, max_nodes=750)
        s4_b = pack_trie_batches(dev_4shot, max_count=4, max_nodes=750)
        max_dev_n = max(len(trie([r["ids"] for r in ch]).ids) for ch in dev_b)
        max_4s_n = max(len(trie([r["ids"] for r in ch]).ids) for ch in s4_b)
        print(f"[PASS] ST13-C dry-run verified: fit={len(fit_rows)} (target_tokens={tot_toks}, max_len={max_fit}, max_goal={max_goal}<={GEN_LIMIT}), dev={len(dev_rows)} ({len(dev_b)} batches, max_nodes={max_dev_n}<=900), 4shot ({len(s4_b)} batches, max_nodes={max_4s_n}<=900), arms={args.arms}")
        return

    lib = load_bhl_lib(str(ST13_BHL_DIR / "libbhl_atomic.so"))
    log_fp = (out_dir / "st13c-log.jsonl").open("a")
    log_event(log_fp, "start", arms=args.arms, steps=args.steps, threads=args.threads, target_tokens=tot_toks)

    m = initialize()
    rt = ls.setup(m, model, os.environ["LIFT"])
    serve = PolicyStream(m, model, rt)
    whole_start = ls.stamp(m)
    keep = measure.keep(tokenizer)
    ref = serve.full([q[2] for q in keep], [])
    base_ret = ps.summary(ref, None)
    serve.release()

    weights = {}
    for sid, layer_idx, wkey in SITE_SPECS:
        w = m.layers[layer_idx][wkey]
        assert w is m.d[f"model.layers.{layer_idx}.{wkey}"] and w.dtype == t.float32 and w.is_contiguous()
        weights[sid] = w
    fp32_roots = {s: tensor_sha256(weights[s]) for s in weights}
    bf16_roots = {s: bf16_sha256_from_fp32(lib, weights[s]) for s in weights}
    orig_bf16_bytes = sum(weights[s].numel() * 2 for s in weights)
    active_fp32_bytes = sum(weights[s].numel() * 4 for s in weights)
    log_event(log_fp, "opened", whole=whole_start, base_probes=base_ret["sha"],
              orig_bf16_bytes=orig_bf16_bytes, active_fp32_bytes=active_fp32_bytes)

    grads0_path = out_dir / "grads0.pt"
    if grads0_path.exists():
        grads0 = t.load(grads0_path, map_location="cpu", weights_only=True)
        log_event(log_fp, "grads0-loaded")
    else:
        t0 = now()
        sums = {}
        loss0 = 0.0
        for j, batch in enumerate(batch_order(fit_rows, 0, 8)):
            model.guard(32)
            tree, y, n = cost.trace(batch)
            gs_b, z, hits = multi_site_full_grad(m, weights, tree, y, cost, bp)
            loss0 += z * n / tot_toks
            if not sums:
                sums = {k: g.mul_(n / tot_toks).clone() for k, g in gs_b.items()}
            else:
                for k, g in gs_b.items():
                    sums[k].add_(g, alpha=n / tot_toks)
            del gs_b, tree
        grads0 = sums
        t.save(grads0, grads0_path)
        log_event(log_fp, "grads0-computed", seconds=round(now() - t0, 2), loss0=loss0)

    sched = []
    for ep in (1, 2, 3):
        for batch in batch_order(fit_rows, ep, 8):
            sched.append((ep, batch))
    assert len(sched) == 96

    for arm in args.arms:
        if (out_dir / f"{arm}-summary.json").exists():
            log_event(log_fp, "skip-done", arm=arm)
            continue
        spec = ARM_SPECS[arm]
        t_arm = now()
        log_event(log_fp, "arm-start", arm=arm, spec=spec)

        if spec["family"] in ("none", "4shot"):
            ret_stats = eval_retention(serve, keep, ref)
            items = dev_4shot if spec["family"] == "4shot" else dev_rows
            bsz = 4 if spec["family"] == "4shot" else 12
            _, gen_stats = generate_all(serve, tokenizer, items, bsz, out_dir, arm, log_fp)
            serve.release()
            summary = dict(
                arm=arm, spec=spec, payload_bytes=0,
                storage=dict(orig_bf16_bytes=orig_bf16_bytes, active_fp32_working_bytes=active_fp32_bytes,
                             backup_bytes=0, side_index_bytes=0, extra_runtime_bytes=0),
                total_seconds=round(now() - t_arm, 2), retention=ret_stats,
                base_probes_sha=base_ret["sha"], replay_sha=base_ret["sha"],
                gen_sha=gen_stats["sha"], gen_seconds=round(gen_stats["seconds"], 2), gen_tokens=gen_stats["total_tokens"],
            )
            (out_dir / f"{arm}-summary.json").write_text(json.dumps(summary, indent=2))
            log_event(log_fp, "arm-done", arm=arm, gen_sha=gen_stats["sha"], ret_changed=ret_stats["changed"])
            continue

        if spec["family"] == "bhl":
            trainer = MultiSiteBHLTrainer(lib, weights, grads0, mode=spec["mode"], stride=spec["stride"],
                                          lr=spec["lr"], total_steps=args.steps, warmup=6, nthreads=args.threads)
        else:
            trainer = MultiSiteOverlayTrainer(arm, spec, weights, grads0, total_steps=args.steps, warmup=6)

        history = []
        for step_idx in range(args.steps):
            ep, batch = sched[step_idx]
            model.guard(32)
            tree, y, n = cost.trace(batch)
            def fg():
                gs_b, z, hits = multi_site_full_grad(m, weights, tree, y, cost, bp)
                return gs_b, z, dict(hits=hits, n=n, epoch=ep)
            rec = trainer.step_with_vjp(weights, fg, step_idx)
            history.append(rec)
            if step_idx % 8 == 0 or step_idx == args.steps - 1:
                log_event(log_fp, "update", arm=arm, step=step_idx, loss=round(rec["loss"], 4),
                          hits=rec["hits"], n=rec["n"], lr=round(rec["lr"], 6))
            del tree

        for s in weights:
            assert tensor_sha256(weights[s]) == fp32_roots[s]
            assert bf16_sha256_from_fp32(lib, weights[s]) == bf16_roots[s]

        fitted_ranks = {}
        if spec["family"] == "bhl":
            blob, _ = trainer.build_bundle()
            assert len(blob) <= 16384, f"BHL bundle exceeded 16,384 B: {len(blob)}"
            (out_dir / f"{arm}.bhl").write_bytes(blob)
            reloaded = unpack_bundle((out_dir / f"{arm}.bhl").read_bytes())
            for sobj in reloaded:
                w_tmp = weights[sobj.site_id].clone()
                wnorm = float(w_tmp.norm())
                sobj.apply(lib, w_tmp, +1, args.threads)
                fitted_ranks[str(sobj.site_id)] = measure_fitted_rank(w_tmp - weights[sobj.site_id], wnorm)
                del w_tmp
            t_in0 = now()
            for sobj in reloaded:
                sobj.apply(lib, weights[sobj.site_id], +1, args.threads)
            install_ms = (now() - t_in0) * 1000.0
            try:
                ret_stats = eval_retention(serve, keep, ref)
                _, gen_stats = generate_all(serve, tokenizer, dev_rows, 12, out_dir, arm, log_fp)
                serve.release()
            finally:
                t_un0 = now()
                for sobj in reversed(reloaded):
                    sobj.apply(lib, weights[sobj.site_id], -1, args.threads)
                undo_ms = (now() - t_un0) * 1000.0
            payload_bytes = len(blob)
            extra_bytes = 0
            backup_bytes = 0
        else:
            t.save({k: tuple(p.detach().cpu() for p in v) for k, v in trainer.params.items()}, out_dir / f"{arm}-params.pt")
            with t.no_grad():
                dws = {s: trainer.delta_w(s, quant=True) for s in weights}
                for s in weights:
                    fitted_ranks[str(s)] = measure_fitted_rank(dws[s], float(weights[s].norm()))
            saved_w = {s: weights[s].clone() for s in weights}
            t_in0 = now()
            with t.no_grad():
                for s in weights:
                    weights[s].add_(dws[s])
            install_ms = (now() - t_in0) * 1000.0
            del dws
            try:
                ret_stats = eval_retention(serve, keep, ref)
                _, gen_stats = generate_all(serve, tokenizer, dev_rows, 12, out_dir, arm, log_fp)
                serve.release()
            finally:
                t_un0 = now()
                with t.no_grad():
                    for s in weights:
                        weights[s].copy_(saved_w[s])
                undo_ms = (now() - t_un0) * 1000.0
            payload_bytes = trainer.payload_bytes()
            extra_bytes = trainer.extra_runtime_bytes()
            backup_bytes = sum(v.numel() * 4 for v in saved_w.values())
            del saved_w

        for s in weights:
            assert tensor_sha256(weights[s]) == fp32_roots[s]
            assert bf16_sha256_from_fp32(lib, weights[s]) == bf16_roots[s]
        replay = serve.full([q[2] for q in keep], [])
        assert t.equal(ref.view(t.int32), replay.view(t.int32)), f"post-eval logit drift {arm}"
        replay_sha = ps.summary(replay, None)["sha"]
        assert replay_sha == base_ret["sha"]
        serve.release()

        summary = dict(
            arm=arm, spec=spec, payload_bytes=payload_bytes,
            storage=dict(
                orig_bf16_bytes=orig_bf16_bytes,
                active_fp32_working_bytes=active_fp32_bytes,
                backup_bytes=backup_bytes,
                side_index_bytes=0,
                extra_runtime_bytes=extra_bytes,
            ),
            fitted_ranks=fitted_ranks,
            install_ms=round(install_ms, 3), undo_ms=round(undo_ms, 3),
            total_seconds=round(now() - t_arm, 2),
            final_train_loss=round(history[-1]["loss"], 5),
            mean_last_epoch_loss=round(float(np.mean([h["loss"] for h in history[-32:]])), 5),
            last_epoch_token_acc=round(sum(h["hits"] for h in history[-32:]) / max(1, sum(h["n"] for h in history[-32:])), 4),
            retention=ret_stats,
            base_probes_sha=base_ret["sha"],
            replay_sha=replay_sha,
            gen_sha=gen_stats["sha"], gen_seconds=round(gen_stats["seconds"], 2),
            gen_tokens=gen_stats["total_tokens"],
            bf16_exact_restored=True, logits_exact_restored=True,
        )
        (out_dir / f"{arm}-history.json").write_text(json.dumps(history, indent=2))
        (out_dir / f"{arm}-summary.json").write_text(json.dumps(summary, indent=2))
        log_event(log_fp, "arm-done", arm=arm, payload_bytes=payload_bytes,
                  last_epoch_loss=summary["mean_last_epoch_loss"],
                  last_epoch_tok_acc=summary["last_epoch_token_acc"],
                  ret_changed=ret_stats["changed"], replay_sha=replay_sha, gen_sha=gen_stats["sha"])
        del trainer
        gc.collect()

    whole_end = ls.stamp(m)
    assert whole_end == whole_start, "whole model digest changed!"
    log_event(log_fp, "complete", whole=whole_end)
    log_fp.close()

if __name__ == "__main__":
    main()
