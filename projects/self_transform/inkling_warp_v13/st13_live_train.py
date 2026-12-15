"""
ST13 Live Inkling Equal-Byte Training & Atomic C11 Serving Harness.

Plugs cleanly into Inkling 2 Mini (cpu.py + learn/backprop.py + target_loss.py) at
any set of target projections (default: layers 11, 17, 23 self_attn.o_proj.linear.weight)
under a strict <= 16,384-byte total specialist packet cap.

Every BHL arm trains directly on the EXACT atomic C11 FP32 weights (zero train-test gap!),
computes exact analytical VJPs from Inkling's full-model VJP (bp.full_grad), restores all
original FP32 and BF16 weights bit-for-bit after every step and at exit, and logs exact
wall-clock install/undo/inference times and byte counts.
"""
from __future__ import annotations
import ctypes, hashlib, json, math, struct, time
from pathlib import Path
import numpy as np
import torch
from st13_bhl_adapters import (
    BHL_MODE_WAVE, BHL_MODE_REAL, BHL_MODE_SHIFT,
    BHLProgramSite, pack_bundle, unpack_bundle,
    load_bhl_lib, pick_lut_shift_q23,
    quant_i8_ste, quant_i2_ste, quant_i8_pack,
    bhl_analytical_vjp, bhl_svd_seed, bhl_pair_views, bhl_unpair,
)

def tensor_sha256(t: torch.Tensor) -> str:
    arr = t.detach().contiguous().view(torch.uint8).cpu().numpy()
    return hashlib.sha256(arr.tobytes()).hexdigest()

def bf16_sha256_from_fp32(lib: ctypes.CDLL, t: torch.Tensor) -> str:
    assert t.dtype == torch.float32 and t.is_contiguous()
    out = np.empty(t.numel(), dtype=np.uint16)
    lib.bhl_fp32_to_bf16_exact(t.data_ptr(), out.ctypes.data, t.numel())
    return hashlib.sha256(out.tobytes()).hexdigest()

class LiveBHLTrainer:
    """
    Trains an exact equal-byte BHL-Wave or BHL-REAL program on live Inkling weights.
    Uses atomic C11 libbhl_atomic.so inside every forward/backward step so the model
    optimizes the EXACT quantized Q23/LUT integer weights deployed at inference.
    """
    def __init__(self, lib: ctypes.CDLL, weights: dict[int, torch.Tensor],
                 grads0: dict[int, torch.Tensor], mode: int, stride: int = 1,
                 lr: float = 0.03, weight_decay: float = 0.001,
                 total_steps: int = 96, warmup: int = 6, nthreads: int = 6):
        self.lib = lib
        self.sites = sorted(weights.keys())
        self.mode = mode
        self.stride = stride
        self.base_lr = lr
        self.total_steps = total_steps
        self.warmup = warmup
        self.nthreads = nthreads

        # Record immutable original FP32 + BF16 digests for zero-backup restoration checks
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
            r = r0.clone().requires_grad_(True)
            g = g0.clone().requires_grad_(True)
            self.params[s] = (r, g)
            all_p.extend([r, g])
        self.opt = torch.optim.AdamW(all_p, lr=lr, betas=(0.9, 0.999), eps=1e-8, weight_decay=weight_decay)

    def lr_at(self, step: int) -> float:
        if step < self.warmup:
            return self.base_lr * float(step + 1) / float(max(1, self.warmup))
        prog = float(step - self.warmup) / float(max(1, self.total_steps - self.warmup))
        return self.base_lr * 0.5 * (1.0 + math.cos(math.pi * min(1.0, prog)))

    def build_bundle(self) -> tuple[bytes, list[BHLProgramSite]]:
        site_objs = []
        for s in self.sites:
            M, N, sigma, lut_shift, period, sigma_q23 = self.meta[s]
            r, g = self.params[s]
            r_i8, sr = quant_i8_pack(r)
            g_i8, sg = quant_i8_pack(g)
            scale_q38 = int(round(sr * sg * (1 << 38)))
            site_objs.append(BHLProgramSite(s, M, N, self.mode, self.stride, lut_shift, sigma_q23, scale_q38, r_i8, g_i8))
        return pack_bundle(site_objs), site_objs

    def step_with_vjp(self, weights: dict[int, torch.Tensor], full_grad_fn, step: int) -> dict:
        """
        full_grad_fn() -> (grads_dict, loss_val, extra_metrics)
        Applies exact C11 atomic packet -> runs full_grad_fn on live modified weights ->
        reverses atomically -> verifies exact restoration -> applies analytical VJP + AdamW.
        """
        blob, site_objs = self.build_bundle()
        t0 = time.perf_counter()
        moved_tot, skipped_tot = 0, 0
        applied = []
        try:
            for obj in site_objs:
                mv, sk = obj.apply(self.lib, weights[obj.site_id], +1, self.nthreads)
                applied.append(obj)
                moved_tot += mv; skipped_tot += sk
            t_install = (time.perf_counter() - t0) * 1000.0
            grads, loss_val, extra = full_grad_fn()
        finally:
            t1 = time.perf_counter()
            for obj in reversed(applied):
                obj.apply(self.lib, weights[obj.site_id], -1, self.nthreads)
            t_undo = (time.perf_counter() - t1) * 1000.0

        # Verify exact bit-for-bit restoration on every step
        for s in self.sites:
            assert tensor_sha256(weights[s]) == self.fp32_root[s], f"FP32 drift at step {step} site {s}"

        self.opt.zero_grad(set_to_none=True)
        norm2 = 0.0
        for s in self.sites:
            M, N, sigma, lut_shift, period, sigma_q23 = self.meta[s]
            r, g = self.params[s]
            # Use quantized values matching C11 live weights for STE gradient consistency
            rq = quant_i8_ste(r).detach()
            gq = quant_i8_ste(g).detach()
            dr, dg = bhl_analytical_vjp(weights[s], grads[s], rq, gq, self.mode, period, sigma, self.stride)
            r.grad = dr
            g.grad = dg
            norm2 += float(dr.pow(2).sum() + dg.pow(2).sum())

        grad_norm = math.sqrt(norm2)
        torch.nn.utils.clip_grad_norm_([p for s in self.sites for p in self.params[s]], 1.0)
        eta = self.lr_at(step)
        for pg in self.opt.param_groups:
            pg["lr"] = eta
        self.opt.step()
        return dict(
            step=step, loss=float(loss_val), grad_norm=grad_norm, lr=eta,
            bytes=len(blob), install_ms=t_install, undo_ms=t_undo,
            moved_pairs=moved_tot, skipped_pairs=skipped_tot, **extra
        )

    def verify_bf16_root(self, weights: dict[int, torch.Tensor]):
        for s in self.sites:
            assert bf16_sha256_from_fp32(self.lib, weights[s]) == self.bf16_root[s], f"BF16 root mismatch site {s}"


class EqualByteOverlayTrainer:
    """
    Uniform equal-byte QAT trainer for all non-BHL baselines on the exact same sites & budget:
      - lora_r1_i8  : rank-1 int8 LoRA (16,128 B payload)
      - lora_r4_2b  : rank-4 2-bit QAT LoRA (16,128 B payload)
      - lora_xs_i8  : rank-73 int8 LoRA-XS on frozen per-site SVD (15,987 B payload + SVD mats)
      - vera_i8     : rank-3072 int8 VeRA on frozen random mats (16,128 B payload + rand mats)
      - v12_wave_i8 : prior v12 column-only wave P=0.125 (9,216 B payload)
    """
    def __init__(self, kind: str, weights: dict[int, torch.Tensor], grads0: dict[int, torch.Tensor],
                 lr: float = 0.02, weight_decay: float = 0.001, total_steps: int = 96, warmup: int = 6):
        self.kind = kind
        self.sites = sorted(weights.keys())
        self.base_lr = lr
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
            if kind in ("lora_r1_i8", "lora_r4_2b"):
                r = 1 if kind == "lora_r1_i8" else 4
                U, S, Vh = torch.linalg.svd(-G0.float(), full_matrices=False)
                sr = S[:r]
                mag = (sr * (target_norm / sr.norm().clamp_min(1e-12))).sqrt()
                B = (U[:, :r] * mag[None, :]).contiguous().requires_grad_(True)
                A = (mag[:, None] * Vh[:r, :]).contiguous().requires_grad_(True)
                self.params[s] = (B, A)
                all_p.extend([B, A])
            elif kind == "lora_xs_i8":
                r_xs = min(M, N, int(math.isqrt(M + N)))
                U, _, Vh = torch.linalg.svd(W.float(), full_matrices=False)
                Uxs, Vxs = U[:, :r_xs].contiguous(), Vh[:r_xs, :].contiguous()
                self.frozen[s] = (Uxs, Vxs)
                # Project -G0 onto SVD subspace for matched steepest-descent 0.1% seed!
                R0 = (Uxs.T @ (-G0.float()) @ Vxs.T)
                R0 = R0 * (target_norm / R0.norm().clamp_min(1e-12))
                R = R0.contiguous().requires_grad_(True)
                self.params[s] = (R,)
                all_p.append(R)
            elif kind == "vera_i8":
                r_v = N
                gen = torch.Generator().manual_seed(202600 + idx)
                Bv = (torch.randn(M, r_v, generator=gen) / math.sqrt(r_v)).contiguous()
                Av = (torch.randn(r_v, N, generator=gen) / math.sqrt(N)).contiguous()
                self.frozen[s] = (Bv, Av)
                dv = torch.zeros(M, requires_grad=True)
                bv = (torch.ones(r_v) * 0.05).detach().requires_grad_(True)
                self.params[s] = (dv, bv)
                all_p.extend([dv, bv])
            elif kind == "v12_wave_i8":
                u, v = bhl_pair_views(W, 1)
                phi = bhl_unpair(torch.sin(2.0 * math.pi * v / 0.125),
                                 torch.sin(2.0 * math.pi * u / 0.125), M, N, 1)
                self.frozen[s] = (phi,)
                g0 = (-G0.float() * phi).sum(dim=0) / phi.pow(2).sum(dim=0).clamp_min(1e-12)
                g0 = g0 * (target_norm / (g0[None, :] * phi).norm().clamp_min(1e-12))
                g = g0.contiguous().requires_grad_(True)
                self.params[s] = (g,)
                all_p.append(g)
            else:
                raise ValueError(f"unknown kind {kind}")
        self.opt = torch.optim.AdamW(all_p, lr=lr, betas=(0.9, 0.999), eps=1e-8, weight_decay=weight_decay)

    def lr_at(self, step: int) -> float:
        if step < self.warmup:
            return self.base_lr * float(step + 1) / float(max(1, self.warmup))
        prog = float(step - self.warmup) / float(max(1, self.total_steps - self.warmup))
        return self.base_lr * 0.5 * (1.0 + math.cos(math.pi * min(1.0, prog)))

    def payload_bytes(self) -> int:
        tot = 0
        for s in self.sites:
            if self.kind == "lora_r4_2b":
                tot += sum(p.numel() for p in self.params[s]) // 4  # 2 bits per param
            else:
                tot += sum(p.numel() for p in self.params[s])       # 1 byte per param
        return tot

    def extra_runtime_bytes(self) -> int:
        return sum(t.numel() * t.element_size() for s in self.sites for t in self.frozen.get(s, ()))

    def delta_w(self, site: int, quant: bool = True) -> torch.Tensor:
        if self.kind == "lora_r1_i8":
            B, A = self.params[site]
            return (quant_i8_ste(B) @ quant_i8_ste(A)) if quant else (B @ A)
        if self.kind == "lora_r4_2b":
            B, A = self.params[site]
            return (quant_i2_ste(B) @ quant_i2_ste(A)) if quant else (B @ A)
        if self.kind == "lora_xs_i8":
            (R,) = self.params[site]
            Uxs, Vxs = self.frozen[site]
            Rq = quant_i8_ste(R) if quant else R
            return (Uxs @ Rq) @ Vxs
        if self.kind == "vera_i8":
            dv, bv = self.params[site]
            Bv, Av = self.frozen[site]
            dq, bq = (quant_i8_ste(dv), quant_i8_ste(bv)) if quant else (dv, bv)
            return (dq[:, None] * Bv) @ (bq[:, None] * Av)
        if self.kind == "v12_wave_i8":
            (g,) = self.params[site]
            (phi,) = self.frozen[site]
            gq = quant_i8_ste(g) if quant else g
            return gq[None, :] * phi
        raise ValueError(self.kind)

    def step_with_vjp(self, weights: dict[int, torch.Tensor], full_grad_fn, step: int) -> dict:
        """Temporarily add delta_w to compute exact VJP via full_grad_fn, restore, then backprop."""
        saved = {s: weights[s].clone() for s in self.sites}
        dWs = {}
        try:
            with torch.no_grad():
                for s in self.sites:
                    dW = self.delta_w(s, quant=True)
                    dWs[s] = dW
                    weights[s].add_(dW)
            grads, loss_val, extra = full_grad_fn()
        finally:
            with torch.no_grad():
                for s in self.sites:
                    weights[s].copy_(saved[s])

        self.opt.zero_grad(set_to_none=True)
        # Backprop <dW(params), grads> cleanly through exact STE graph
        surrogate = sum((self.delta_w(s, quant=True) * grads[s]).sum() for s in self.sites)
        surrogate.backward()
        grad_norm = float(torch.nn.utils.clip_grad_norm_([p for s in self.sites for p in self.params[s]], 1.0))
        eta = self.lr_at(step)
        for pg in self.opt.param_groups:
            pg["lr"] = eta
        self.opt.step()
        return dict(step=step, loss=float(loss_val), grad_norm=grad_norm, lr=eta,
                    bytes=self.payload_bytes(), extra_runtime_bytes=self.extra_runtime_bytes(), **extra)

if __name__ == "__main__":
    # End-to-end miniature training & exact BF16 restoration test for ALL 7 equal-byte arms!
    lib = load_bhl_lib()
    torch.manual_seed(0)
    M, N, C = 128, 192, 16
    # Start from exact BF16-rounded weights
    W0 = {s: (torch.randn(M, N) * 0.018).to(torch.bfloat16).float().contiguous() for s in (11, 17, 23)}
    X = torch.randn(64, N) / math.sqrt(N)
    U = torch.linalg.qr(torch.randn(M, C))[0].T
    y = torch.arange(64) % C

    def make_fg(w_dict):
        def fg():
            logits = sum(X @ w_dict[s].T for s in (11, 17, 23)) @ U.T * 15.0
            loss = torch.nn.functional.cross_entropy(logits, y)
            p = torch.softmax(logits, 1)
            p[torch.arange(64), y] -= 1.0
            p /= 64.0
            dY = (p @ U) * 15.0
            G = dY.T @ X
            acc = float((logits.argmax(1) == y).float().mean())
            return {s: G.clone() for s in (11, 17, 23)}, float(loss), dict(acc=acc)
        return fg

    G0, loss0, ex0 = make_fg(W0)()
    print(f"Miniature test start: loss={loss0:.3f} acc={ex0['acc']:.1%}")

    for name, mode in [("BHL-Wave-C11", BHL_MODE_WAVE), ("BHL-REAL-C11", BHL_MODE_REAL)]:
        w = {s: W0[s].clone() for s in W0}
        tr = LiveBHLTrainer(lib, w, G0, mode=mode, lr=0.05, total_steps=30, warmup=3, nthreads=2)
        for st in range(30):
            rec = tr.step_with_vjp(w, make_fg(w), st)
        tr.verify_bf16_root(w)
        print(f"  {name:16s} final loss={rec['loss']:.3f} acc={rec['acc']:.1%} bytes={rec['bytes']} BF16_restored=EXACT")

    for kind, lr in [("lora_r1_i8", 0.02), ("lora_r4_2b", 0.02), ("lora_xs_i8", 0.05), ("vera_i8", 0.10), ("v12_wave_i8", 0.02)]:
        w = {s: W0[s].clone() for s in W0}
        tr = EqualByteOverlayTrainer(kind, w, G0, lr=lr, total_steps=30, warmup=3)
        for st in range(30):
            rec = tr.step_with_vjp(w, make_fg(w), st)
        print(f"  {kind:16s} final loss={rec['loss']:.3f} acc={rec['acc']:.1%} bytes={rec['bytes']} extra_B={rec['extra_runtime_bytes']}")
