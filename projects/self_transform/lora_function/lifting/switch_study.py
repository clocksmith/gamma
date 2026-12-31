"""Offline synthetic study of two-adapter switching with reversible edits vs plain sum and sequential swap.

Directly tests the bent multi-task target (holding two independent LoRA adapters, each active only on
its own work) across three regimes with exact STTL v2 byte accounting and bit-exact undo:

  Case 1 (Single linear layer, oblique/correlated task subspaces where plain sum has cross-talk):
    Compares Rival (a) plain sum (r4b4), oblique-projected linear cut (r4b4, exact same bytes),
    static coupled lifting_tanh_odd / lifting_sin_odd, Construction I install-time phase-knob
    sin(phi + r_i + c_j) (phi in {0, pi/2}), and Rival (b) two r2b4 cuts installed/removed in turn.

  Case 2 (Single linear layer, overlapping task inputs with distinct task cues):
    Shows every static single-layer weight edit hits the exact same irreducible overlap floor, while
    Construction II (runtime activation tanh-gate hook over two r2b4 cuts, strictly more bytes and
    requiring a runner forward-pass change) and Rival (b) (two cuts swapped in turn) both separate
    the tasks, with Rival (b) strictly smaller and zero runner changes.

  Case 3 (Two-layer nonlinear block y = W2 * tanh(W1 * x), shared content + orthogonal task cues):
    Shows that when the model itself bends via its runtime tanh, plain sum on W2 fails, whereas a
    plain quantized low-rank reversible edit on (W1, W2) (cue-routing gate + routed cuts, zero
    sin(W)/tanh(W)) switches cleanly through the model's own tanh and beats weight-space lifting.

Pure Python 3 standard library. Zero model runs, zero downloads.
"""
import math
import random

import lifting as lf


def _mat_add(a, b):
    return [[a[i][j] + b[i][j] for j in range(len(a[0]))] for i in range(len(a))]


def _mat_sub(a, b):
    return [[a[i][j] - b[i][j] for j in range(len(a[0]))] for i in range(len(a))]


def _mat_mul(a, b):
    m, k, n = len(a), len(a[0]), len(b[0])
    bt = [[b[r][c] for r in range(k)] for c in range(n)]
    return [[math.fsum(a[i][t] * bt[j][t] for t in range(k)) for j in range(n)] for i in range(m)]


def _mat_mul_t(a, b):
    k = len(a[0])
    return [[math.fsum(a[i][t] * b[j][t] for t in range(k)) for j in range(len(b))] for i in range(len(a))]


def _mat_sq_norm(a):
    return math.fsum(x * x for row in a for x in row)


def _mat_std(mat):
    vals = [float(x) for row in mat for x in row]
    mean = math.fsum(vals) / len(vals)
    return max(math.sqrt(math.fsum((x - mean) ** 2 for x in vals) / len(vals)), 1e-6)


def _solve_linear(mat_a, vec_b):
    """Gaussian elimination with partial pivoting for small dense systems."""
    n = len(vec_b)
    if n == 1:
        return [vec_b[0] / mat_a[0][0]] if abs(mat_a[0][0]) > 1e-18 else [0.0]
    aug = [list(mat_a[i]) + [vec_b[i]] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[piv][col]) <= 1e-18:
            continue
        aug[col], aug[piv] = aug[piv], aug[col]
        diag = aug[col][col]
        for j in range(col, n + 1):
            aug[col][j] /= diag
        for r in range(n):
            if r != col and aug[r][col] != 0.0:
                fac = aug[r][col]
                for j in range(col, n + 1):
                    aug[r][j] -= fac * aug[col][j]
    return [aug[i][n] if abs(aug[i][i]) > 1e-12 else 0.0 for i in range(n)]


def _invert_spd(mat, ridge=1e-6):
    """Invert symmetric positive semi-definite matrix (mat + ridge * I)."""
    n = len(mat)
    aug = [
        [mat[i][j] + (ridge if i == j else 0.0) for j in range(n)]
        + [1.0 if i == j else 0.0 for j in range(n)]
        for i in range(n)
    ]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(aug[r][col]))
        aug[col], aug[piv] = aug[piv], aug[col]
        diag = aug[col][col]
        for j in range(col, 2 * n):
            aug[col][j] /= diag
        for r in range(n):
            if r != col and aug[r][col] != 0.0:
                fac = aug[r][col]
                for j in range(col, 2 * n):
                    aug[r][j] -= fac * aug[col][j]
    return [row[n:] for row in aug]


def _cov_matrix(xs):
    """Return X^T X / N for list of row vectors xs."""
    n = len(xs)
    d = len(xs[0])
    cov = [[0.0] * d for _ in range(d)]
    inv_n = 1.0 / n
    for row in xs:
        for i in range(d):
            xi = row[i] * inv_n
            if xi == 0.0:
                continue
            ci = cov[i]
            for j in range(d):
                ci[j] += xi * row[j]
    return cov


def _power_svd_top_r(mat, rank, iters=30, seed=7):
    rows, cols = len(mat), len(mat[0])
    rem = [list(row) for row in mat]
    rng = random.Random(seed)
    out = []
    for _ in range(min(rank, rows, cols)):
        v = [rng.gauss(0.0, 1.0) for _ in range(cols)]
        vn = math.sqrt(math.fsum(x * x for x in v)) or 1.0
        v = [x / vn for x in v]
        u = [0.0] * rows
        s = 0.0
        for _ in range(iters):
            u = [math.fsum(rem[i][j] * v[j] for j in range(cols)) for i in range(rows)]
            un = math.sqrt(math.fsum(x * x for x in u))
            if un <= 1e-12:
                s = 0.0
                break
            u = [x / un for x in u]
            v = [math.fsum(rem[i][j] * u[i] for i in range(rows)) for j in range(cols)]
            s = math.sqrt(math.fsum(x * x for x in v))
            if s <= 1e-12:
                break
            v = [x / s for x in v]
        out.append((u, s, v))
        if s <= 1e-12:
            break
        for i in range(rows):
            ui = s * u[i]
            ri = rem[i]
            for j in range(cols):
                ri[j] -= ui * v[j]
    return out


def _make_stock_f32(rows, cols, seed, std=0.04):
    rng = random.Random(seed)
    return lf.float32_matrix_from_rows([
        [lf.float32_round(lf.round_half_even(rng.gauss(0.0, std) * lf.GRID) / lf.GRID) for _ in range(cols)]
        for _ in range(rows)
    ])


def _make_lora_factors(rows, cols, rank, seed, scales=(0.015, 0.010)):
    """Return (B_list, A_list, full_delta_matrix) for an independent rank-r LoRA adapter."""
    rng = random.Random(seed)
    b_cols = []
    a_rows = []
    full = [[0.0] * cols for _ in range(rows)]
    for k in range(rank):
        u = [rng.gauss(0.0, 1.0) for _ in range(rows)]
        v = [rng.gauss(0.0, 1.0) for _ in range(cols)]
        un = math.sqrt(math.fsum(x * x for x in u))
        vn = math.sqrt(math.fsum(x * x for x in v))
        sc = scales[k] if k < len(scales) else scales[-1] * 0.7
        u = [x / un * math.sqrt(rows) * sc for x in u]
        v = [x / vn * math.sqrt(cols) * 0.15 for x in v]
        b_cols.append(u)
        a_rows.append(v)
        for i in range(rows):
            for j in range(cols):
                full[i][j] += u[i] * v[j]
    return b_cols, a_rows, full


def _pack_lora_terms(rows, cols, b_cols, a_rows, bits):
    terms = [dict(gain=1.0, u=b_cols[k], v=a_rows[k]) for k in range(len(b_cols))]
    return lf.pack_packet('lora', bits, [dict(site_id=0, rows=rows, cols=cols, terms=terms)], grid_mode='float32')


def _apply_and_verify_undo(stock_f32, blob):
    pkt = lf.unpack_packet(blob)
    work = lf.clone_float32_matrix(stock_f32)
    fp0 = lf.fingerprint_float32_matrix(work)
    lf.apply_packet({0: work}, pkt, 1)
    delta = [
        [float(work[i][j]) - float(stock_f32[i][j]) for j in range(len(stock_f32[0]))]
        for i in range(len(stock_f32))
    ]
    lf.apply_packet({0: work}, pkt, -1)
    lf.check(lf.fingerprint_float32_matrix(work) == fp0, f'exact undo failed for {pkt["op_name"]}')
    return delta, pkt


def _task_switch_error(delta_for_t1, delta_for_t2, d1_true, d2_true, x1, x2):
    """Normalized output squared error on Task 1, Task 2, and their mean."""
    y1_true = _mat_mul_t(x1, d1_true)
    y2_true = _mat_mul_t(x2, d2_true)
    e1 = _mat_sq_norm(_mat_mul_t(x1, _mat_sub(delta_for_t1, d1_true))) / max(_mat_sq_norm(y1_true), 1e-18)
    e2 = _mat_sq_norm(_mat_mul_t(x2, _mat_sub(delta_for_t2, d2_true))) / max(_mat_sq_norm(y2_true), 1e-18)
    return 0.5 * (e1 + e2), e1, e2


def _oblique_optimal_lora(b1, a1, d1, b2, a2, d2, x1, x2, rows, cols, bits, ridge_frac=1e-3):
    """Task-normalized regularized rank-(r1+r2) static matrix Delta* = B1 A1_tilde + B2 A2_tilde."""
    s1 = _cov_matrix(x1)
    s2 = _cov_matrix(x2)
    y1_norm = max(_mat_sq_norm(_mat_mul_t(x1, d1)) / len(x1), 1e-12)
    y2_norm = max(_mat_sq_norm(_mat_mul_t(x2, d2)) / len(x2), 1e-12)
    g1 = [[s1[a][b] / y1_norm for b in range(cols)] for a in range(cols)]
    g2 = [[s2[a][b] / y2_norm for b in range(cols)] for a in range(cols)]
    g_sum = _mat_add(g1, g2)
    tr_scale = math.fsum(g_sum[i][i] for i in range(cols)) / cols
    g_inv = _invert_spd(g_sum, ridge=max(ridge_frac * tr_scale, 1e-8))
    p1 = _mat_mul(g1, g_inv)
    p2 = _mat_mul(g2, g_inv)
    a1_tilde = _mat_mul(a1, p1)
    a2_tilde = _mat_mul(a2, p2)
    return _pack_lora_terms(rows, cols, b1 + b2, a1_tilde + a2_tilde, bits)


def _fit_static_lifting_two_task(op_name, stock_f32, d1, d2, x1, x2, channels, bits, steps=80, seed=19):
    """Fit static weight-space lifting T(W) to the combined two-task linear-layer objective."""
    rows, cols = len(stock_f32), len(stock_f32[0])
    half = cols // 2
    sigma = _mat_std(stock_f32)
    s1 = _cov_matrix(x1)
    s2 = _cov_matrix(x2)
    y1_norm = max(_mat_sq_norm(_mat_mul_t(x1, d1)) / len(x1), 1e-12)
    y2_norm = max(_mat_sq_norm(_mat_mul_t(x2, d2)) / len(x2), 1e-12)
    # Combined weighted Gram: L(D) = 0.5*tr((D-D1) G1 (D-D1)^T) + 0.5*tr((D-D2) G2 (D-D2)^T)
    # Gradient w.r.t. D is (D @ (G1 + G2) - (D1 @ G1 + D2 @ G2)).
    g1 = [[s1[a][b] / (2.0 * y1_norm) for b in range(cols)] for a in range(cols)]
    g2 = [[s2[a][b] / (2.0 * y2_norm) for b in range(cols)] for a in range(cols)]
    g_tot = _mat_add(g1, g2)
    rhs_mat = _mat_add(_mat_mul(d1, g1), _mat_mul(d2, g2))

    # Effective target D* = rhs_mat @ G_tot^{-1} (exact static optimum!).
    d_star = _mat_mul(rhs_mat, _invert_spd(g_tot, ridge=1e-4))
    tgt_rms = math.sqrt(max(_mat_sq_norm(d_star) / (rows * cols), 1e-18))

    z_b = [[float(stock_f32[i][2 * j + 1]) / sigma for j in range(half)] for i in range(rows)]
    z_a = [[float(stock_f32[i][2 * j]) / sigma for j in range(half)] for i in range(rows)]
    is_sin = op_name in lf.SIN_OPS
    is_odd = op_name.endswith('_odd')
    cap = 100.0 if is_sin else (lf.LUT_DOMAIN - 0.8)
    inv_sqrt_h = 1.0 / math.sqrt(half)
    inv_sqrt_m = 1.0 / math.sqrt(rows)
    rng = random.Random(seed)

    def mk_ch():
        return dict(
            a=tgt_rms,
            w_local=rng.gauss(0.0, 0.3),
            c=0.0,
            u=[rng.gauss(0.0, 0.5) for _ in range(rows)],
            p=[rng.gauss(0.0, 0.5) for _ in range(half)],
        )

    step1 = [mk_ch() for _ in range(channels)]
    step2 = [mk_ch() for _ in range(channels)]
    m1 = [dict(a=0.0, w_local=0.0, u=[0.0] * rows, p=[0.0] * half) for _ in range(channels)]
    v1 = [dict(a=0.0, w_local=0.0, u=[0.0] * rows, p=[0.0] * half) for _ in range(channels)]
    m2 = [dict(a=0.0, w_local=0.0, u=[0.0] * rows, p=[0.0] * half) for _ in range(channels)]
    v2 = [dict(a=0.0, w_local=0.0, u=[0.0] * rows, p=[0.0] * half) for _ in range(channels)]

    def phi_d(x):
        if is_sin:
            return math.sin(x), math.cos(x)
        th = math.tanh(x)
        return th, 1.0 - th * th

    def fwd_half(ch_list, zp):
        bases, derivs = [], []
        for ch in ch_list:
            u, p, wl = ch['u'], ch['p'], ch['w_local']
            sv = [math.fsum(zp[i][j] * p[j] for j in range(half)) * inv_sqrt_h for i in range(rows)]
            tv = [math.fsum(u[i] * zp[i][j] for i in range(rows)) * inv_sqrt_m for j in range(half)]
            ph = [[0.0] * half for _ in range(rows)]
            dp = [[0.0] * half for _ in range(rows)]
            for i in range(rows):
                for j in range(half):
                    arg = sv[i] + tv[j] + wl * zp[i][j]
                    if not is_sin:
                        arg = max(-cap, min(cap, arg))
                    ph[i][j], dp[i][j] = phi_d(arg)
            bases.append(ph)
            derivs.append(dp)
        return bases, derivs

    b1_c, b2_c, eps = 0.9, 0.999, 1e-8
    for st in range(1, steps + 1):
        b1_l, d1_l = fwd_half(step1, z_b)
        pred_a = [[math.fsum(step1[k]['a'] * b1_l[k][i][j] for k in range(channels)) for j in range(half)] for i in range(rows)]
        z_a_eff = [[z_a[i][j] + pred_a[i][j] / sigma for j in range(half)] for i in range(rows)]
        b2_l, d2_l = fwd_half(step2, z_a_eff)
        pred_b = [[math.fsum(step2[k]['a'] * b2_l[k][i][j] for k in range(channels)) for j in range(half)] for i in range(rows)]

        pred_full = [[0.0] * cols for _ in range(rows)]
        for i in range(rows):
            for j in range(half):
                pred_full[i][2 * j] = pred_a[i][j]
                pred_full[i][2 * j + 1] = pred_b[i][j]
        grad_full = _mat_sub(_mat_mul(pred_full, g_tot), rhs_mat)
        grad_a = [[grad_full[i][2 * j] for j in range(half)] for i in range(rows)]
        grad_b = [[grad_full[i][2 * j + 1] for j in range(half)] for i in range(rows)]

        decay = 0.5 * (1.0 + math.cos(math.pi * st / steps))
        lr_vec = 0.08 * decay
        lr_a = 0.25 * tgt_rms * decay
        bc1, bc2 = 1.0 - b1_c ** st, 1.0 - b2_c ** st

        for ch_list, b_l, d_l, g_h, zp, ms_l, vs_l in (
            (step1, b1_l, d1_l, grad_a, z_b, m1, v1),
            (step2, b2_l, d2_l, grad_b, z_a_eff, m2, v2),
        ):
            for idx, ch in enumerate(ch_list):
                ph, dp = b_l[idx], d_l[idx]
                a = ch['a']
                ga = 2.0 * math.fsum(g_h[i][j] * ph[i][j] for i in range(rows) for j in range(half))
                gw = 0.0
                gs = [0.0] * rows
                gt = [0.0] * half
                for i in range(rows):
                    rs = 0.0
                    for j in range(half):
                        g_arg = 2.0 * a * g_h[i][j] * dp[i][j]
                        rs += g_arg
                        gt[j] += g_arg
                        gw += g_arg * zp[i][j]
                    gs[i] = rs
                gp = [math.fsum(zp[i][j] * gs[i] for i in range(rows)) * inv_sqrt_h for j in range(half)]
                gu = [math.fsum(zp[i][j] * gt[j] for j in range(half)) * inv_sqrt_m for i in range(rows)]
                ms, vs = ms_l[idx], vs_l[idx]
                for name, gr, lr in (('a', ga, lr_a), ('w_local', gw, lr_vec)):
                    ms[name] = b1_c * ms[name] + (1.0 - b1_c) * gr
                    vs[name] = b2_c * vs[name] + (1.0 - b2_c) * gr * gr
                    ch[name] -= lr * (ms[name] / bc1) / (math.sqrt(vs[name] / bc2) + eps)
                if not is_sin:
                    ch['w_local'] = max(-2.0, min(2.0, ch['w_local']))
                if is_odd:
                    ch['c'] = 0.0
                for vname, gvec in (('u', gu), ('p', gp)):
                    mv, vv, pv = ms[vname], vs[vname], ch[vname]
                    for q in range(len(pv)):
                        mv[q] = b1_c * mv[q] + (1.0 - b1_c) * gvec[q]
                        vv[q] = b2_c * vv[q] + (1.0 - b2_c) * gvec[q] * gvec[q]
                        pv[q] -= lr_vec * (mv[q] / bc1) / (math.sqrt(vv[q] / bc2) + eps)
                        if not is_sin:
                            pv[q] = max(-2.0, min(2.0, pv[q]))

    lut = lf.build_lut(op_name)
    if not is_sin:
        for ch_list, zp in ((step1, z_b), (step2, z_a)):
            for ch in ch_list:
                u_q, u_s = lf.quantize_vector(ch['u'], bits)
                p_q, p_s = lf.quantize_vector(ch['p'], bits)
                uf = [c * u_s for c in u_q]
                pf = [c * p_s for c in p_q]
                sv = [math.fsum(zp[i][j] * pf[j] for j in range(half)) * inv_sqrt_h for i in range(rows)]
                tv = [math.fsum(uf[i] * zp[i][j] for i in range(rows)) * inv_sqrt_m for j in range(half)]
                mx = max(abs(sv[i] + tv[j] + ch['w_local'] * zp[i][j]) for i in range(rows) for j in range(half))
                if mx > lf.LUT_DOMAIN * 0.90:
                    sh = (lf.LUT_DOMAIN * 0.85) / mx
                    ch['u'] = [x * sh for x in ch['u']]
                    ch['p'] = [x * sh for x in ch['p']]
                    ch['w_local'] *= sh
    return lf.pack_packet(
        op_name, bits, [dict(site_id=0, rows=rows, cols=cols, sigma=sigma, step1=step1, step2=step2)],
        lut=lut, grid_mode='float32',
    )


def _fit_phase_knob_sin(d1, d2, x1, x2, channels, bits, steps=80, seed=29):
    """Construction I: install-time phase-knob sine edit sin(phi + r_i + g_j) for phi in {0, pi/2}.

    Returns a pair of self-describing packets (phi=0 and phi=pi/2) sharing identical (r, g, c, a) tables.
    """
    rows, cols = len(d1), len(d1[0])
    s1 = _cov_matrix(x1)
    s2 = _cov_matrix(x2)
    y1_norm = max(_mat_sq_norm(_mat_mul_t(x1, d1)) / len(x1), 1e-12)
    y2_norm = max(_mat_sq_norm(_mat_mul_t(x2, d2)) / len(x2), 1e-12)
    g1 = [[s1[a][b] / (2.0 * y1_norm) for b in range(cols)] for a in range(cols)]
    g2 = [[s2[a][b] / (2.0 * y2_norm) for b in range(cols)] for a in range(cols)]

    # Warm-start from joint SVD of (D1, D2) via atan2 phase pairing.
    svd1 = _power_svd_top_r(d1, channels, iters=25, seed=seed)
    svd2 = _power_svd_top_r(d2, channels, iters=25, seed=seed + 1)
    rng = random.Random(seed)
    terms = []
    for k in range(channels):
        if k < len(svd1) and k < len(svd2):
            u1, _, v1 = svd1[k]
            u2, _, v2 = svd2[k]
            r0 = [math.atan2(u1[i], u2[i]) for i in range(rows)]
            g0 = [math.atan2(v2[j], v1[j]) for j in range(cols)]
        else:
            r0 = [rng.uniform(-math.pi, math.pi) for _ in range(rows)]
            g0 = [rng.uniform(-math.pi, math.pi) for _ in range(cols)]
        terms.append(dict(a=0.01, c=0.0, r=r0, g=g0))

    m_st = [dict(c=0.0, r=[0.0] * rows, g=[0.0] * cols) for _ in range(channels)]
    v_st = [dict(c=0.0, r=[0.0] * rows, g=[0.0] * cols) for _ in range(channels)]
    b1_c, b2_c, eps = 0.9, 0.999, 1e-8

    for st in range(1, steps + 1):
        sin_b, cos_b = [], []
        for p in terms:
            sb = [[0.0] * cols for _ in range(rows)]
            cb = [[0.0] * cols for _ in range(rows)]
            for i in range(rows):
                ri = p['r'][i] + p['c']
                for j in range(cols):
                    arg = ri + p['g'][j]
                    sb[i][j] = math.sin(arg)
                    cb[i][j] = math.cos(arg)
            sin_b.append(sb)
            cos_b.append(cb)

        # Solve exact shared scalar gains a_0..a_{C-1} jointly across phi=0 (sin -> D1) and phi=pi/2 (cos -> D2)!
        grm = [[0.0] * channels for _ in range(channels)]
        rhs = [0.0] * channels
        sg1 = [_mat_mul(b, g1) for b in sin_b]
        cg2 = [_mat_mul(b, g2) for b in cos_b]
        for k in range(channels):
            rhs[k] = (
                math.fsum(d1[i][j] * sg1[k][i][j] for i in range(rows) for j in range(cols))
                + math.fsum(d2[i][j] * cg2[k][i][j] for i in range(rows) for j in range(cols))
            )
            for m in range(k, channels):
                val = (
                    math.fsum(sin_b[m][i][j] * sg1[k][i][j] for i in range(rows) for j in range(cols))
                    + math.fsum(cos_b[m][i][j] * cg2[k][i][j] for i in range(rows) for j in range(cols))
                )
                grm[k][m] = grm[m][k] = val
            grm[k][k] += 1e-10
        a_opt = _solve_linear(grm, rhs)
        for k, p in enumerate(terms):
            p['a'] = a_opt[k]

        pred1 = [[math.fsum(terms[k]['a'] * sin_b[k][i][j] for k in range(channels)) for j in range(cols)] for i in range(rows)]
        pred2 = [[math.fsum(terms[k]['a'] * cos_b[k][i][j] for k in range(channels)) for j in range(cols)] for i in range(rows)]
        grad1 = _mat_mul(_mat_sub(pred1, d1), g1)
        grad2 = _mat_mul(_mat_sub(pred2, d2), g2)

        lr = 0.10 * 0.5 * (1.0 + math.cos(math.pi * st / steps))
        bc1, bc2 = 1.0 - b1_c ** st, 1.0 - b2_c ** st
        for k, p in enumerate(terms):
            a = p['a']
            sb, cb = sin_b[k], cos_b[k]
            gr = [0.0] * rows
            gg = [0.0] * cols
            gc = 0.0
            for i in range(rows):
                rs = 0.0
                for j in range(cols):
                    # d/darg [sin(arg)] = cos(arg); d/darg [cos(arg)] = -sin(arg).
                    g_arg = 2.0 * a * (grad1[i][j] * cb[i][j] - grad2[i][j] * sb[i][j])
                    rs += g_arg
                    gg[j] += g_arg
                gr[i] = rs
                gc += rs
            ms, vs = m_st[k], v_st[k]
            ms['c'] = b1_c * ms['c'] + (1.0 - b1_c) * gc
            vs['c'] = b2_c * vs['c'] + (1.0 - b2_c) * gc * gc
            p['c'] -= lr * (ms['c'] / bc1) / (math.sqrt(vs['c'] / bc2) + eps)
            for vname, gvec in (('r', gr), ('g', gg)):
                mv, vv, pv = ms[vname], vs[vname], p[vname]
                for q in range(len(pv)):
                    mv[q] = b1_c * mv[q] + (1.0 - b1_c) * gvec[q]
                    vv[q] = b2_c * vv[q] + (1.0 - b2_c) * gvec[q] * gvec[q]
                    pv[q] -= lr * (mv[q] / bc1) / (math.sqrt(vv[q] / bc2) + eps)

    lut = lf.build_lut('free_phase_sin')
    site = [dict(site_id=0, rows=rows, cols=cols, terms=terms)]
    blob_0 = lf.pack_packet('free_phase_sin', bits, site, lut=lut, grid_mode='float32', phase_shift=0.0)
    blob_pi2 = lf.pack_packet('free_phase_sin', bits, site, lut=lut, grid_mode='float32', phase_shift=math.pi / 2.0)
    return blob_0, blob_pi2


def run_case_1_single_layer_oblique(*, rows=24, cols=32, seed=42):
    """Case 1: Single linear layer, oblique (tilted 35 deg) linearly separable subspaces (plain sum has cross-talk)."""
    stock_f32 = _make_stock_f32(rows, cols, seed=seed)
    b1, a1, d1 = _make_lora_factors(rows, cols, 2, seed=seed + 10)
    b2, a2, d2 = _make_lora_factors(rows, cols, 2, seed=seed + 20)

    rng = random.Random(seed + 30)
    ortho = []
    for _ in range(16):
        v = [rng.gauss(0.0, 1.0) for _ in range(cols)]
        for q in ortho:
            dot = math.fsum(v[j] * q[j] for j in range(cols))
            v = [v[j] - dot * q[j] for j in range(cols)]
        vn = math.sqrt(math.fsum(x * x for x in v))
        ortho.append([x / vn for x in v])
    e_basis = ortho[:8]
    f_basis = ortho[8:16]
    cos_t, sin_t = math.cos(math.radians(35.0)), math.sin(math.radians(35.0))
    t1_basis = e_basis
    t2_basis = [[cos_t * e_basis[k][j] + sin_t * f_basis[k][j] for j in range(cols)] for k in range(8)]

    def sample_inputs(task_basis, n_samp, s_seed):
        sr = random.Random(s_seed)
        out = []
        for _ in range(n_samp):
            coeffs = [sr.gauss(0.0, 1.0) for _ in range(8)]
            out.append([math.fsum(coeffs[k] * task_basis[k][j] for k in range(8)) for j in range(cols)])
        return out

    x1_tr, x2_tr = sample_inputs(t1_basis, 60, seed + 100), sample_inputs(t2_basis, 60, seed + 200)
    x1_va, x2_va = sample_inputs(t1_basis, 60, seed + 300), sample_inputs(t2_basis, 60, seed + 400)

    blob_c1_b4 = _pack_lora_terms(rows, cols, b1, a1, 4)
    blob_c2_b4 = _pack_lora_terms(rows, cols, b2, a2, 4)
    blob_c1_b2 = _pack_lora_terms(rows, cols, b1, a1, 2)
    blob_c2_b2 = _pack_lora_terms(rows, cols, b2, a2, 2)
    blob_sum = _pack_lora_terms(rows, cols, b1 + b2, a1 + a2, 4)
    blob_obl = _oblique_optimal_lora(b1, a1, d1, b2, a2, d2, x1_tr, x2_tr, rows, cols, 4, ridge_frac=1e-4)
    blob_ltanh = _fit_static_lifting_two_task('lifting_tanh_odd', stock_f32, d1, d2, x1_tr, x2_tr, 2, 4, seed=seed)
    blob_lsin = _fit_static_lifting_two_task('lifting_sin_odd', stock_f32, d1, d2, x1_tr, x2_tr, 2, 4, seed=seed)
    blob_knob_0, blob_knob_pi2 = _fit_phase_knob_sin(d1, d2, x1_tr, x2_tr, 2, 4, seed=seed)

    results = {}
    for name, blob_a, blob_b, shared_blob, mode in (
        ('plain_sum_r4b4', blob_sum, blob_sum, True, 'static_1_edit'),
        ('oblique_lora_r4b4', blob_obl, blob_obl, True, 'static_1_edit'),
        ('lifting_tanh_odd_c2b4', blob_ltanh, blob_ltanh, True, 'static_1_edit'),
        ('lifting_sin_odd_c2b4', blob_lsin, blob_lsin, True, 'static_1_edit'),
        ('phase_knob_sin_c2b4', blob_knob_0, blob_knob_pi2, True, 'swap_phase_knob'),
        ('swap_two_cuts_r2b2', blob_c1_b2, blob_c2_b2, False, 'swap_2_cuts'),
        ('swap_two_cuts_r2b4', blob_c1_b4, blob_c2_b4, False, 'swap_2_cuts'),
    ):
        da, pkt_a = _apply_and_verify_undo(stock_f32, blob_a)
        db, pkt_b = _apply_and_verify_undo(stock_f32, blob_b)
        mean_e, e1, e2 = _task_switch_error(da, db, d1, d2, x1_va, x2_va)
        pay_a = len(blob_a) - lf.HEAD_STRUCT.size - 2 * len(pkt_a['lut']) - 32
        pay_b = len(blob_b) - lf.HEAD_STRUCT.size - 2 * len(pkt_b['lut']) - 32
        payload_bytes = pay_a if shared_blob else (pay_a + pay_b)
        total_bytes = len(blob_a) if shared_blob else (len(blob_a) + len(blob_b))
        results[name] = dict(
            mode=mode,
            payload_bytes=payload_bytes,
            total_bytes=total_bytes,
            val_mean_err=round(mean_e, 4),
            val_t1_err=round(e1, 4),
            val_t2_err=round(e2, 4),
            undo_bit_exact=True,
        )
    return results


def run_case_2_single_layer_overlapping(*, rows=24, cols=32, seed=52):
    """Case 2: Single linear layer, 100% overlapping content u + 1D task cue c_1 vs c_2.

    Uses n_train=200, n_val=60 per task (increased from 40/40 in f38e90e7c to avoid 32D sample-covariance
    overfitting). Includes plain half-sum 0.5*(D1+D2) and regularized task-normalized oblique LoRA alongside
    static lifting, phase-knob sin, Rival (b) two swapped cuts, and Construction II runtime tanh-gate hook.
    """
    stock_f32 = _make_stock_f32(rows, cols, seed=seed)
    b1, a1, d1 = _make_lora_factors(rows, cols, 2, seed=seed + 10)
    b2, a2, d2 = _make_lora_factors(rows, cols, 2, seed=seed + 20)

    def sample_overlap(cue_sign, n_samp, s_seed):
        sr = random.Random(s_seed)
        return [[sr.gauss(0.0, 0.6) for _ in range(cols - 1)] + [cue_sign * 1.5] for _ in range(n_samp)]

    x1_tr, x2_tr = sample_overlap(+1.0, 200, seed + 100), sample_overlap(-1.0, 200, seed + 200)
    x1_va, x2_va = sample_overlap(+1.0, 60, seed + 300), sample_overlap(-1.0, 60, seed + 400)

    blob_c1 = _pack_lora_terms(rows, cols, b1, a1, 4)
    blob_c2 = _pack_lora_terms(rows, cols, b2, a2, 4)
    blob_c1_b2 = _pack_lora_terms(rows, cols, b1, a1, 2)
    blob_c2_b2 = _pack_lora_terms(rows, cols, b2, a2, 2)
    blob_sum = _pack_lora_terms(rows, cols, b1 + b2, a1 + a2, 4)
    a1_half = [[0.5 * x for x in row] for row in a1]
    a2_half = [[0.5 * x for x in row] for row in a2]
    blob_half = _pack_lora_terms(rows, cols, b1 + b2, a1_half + a2_half, 4)
    blob_obl = _oblique_optimal_lora(b1, a1, d1, b2, a2, d2, x1_tr, x2_tr, rows, cols, 4, ridge_frac=0.05)
    blob_ltanh = _fit_static_lifting_two_task('lifting_tanh_odd', stock_f32, d1, d2, x1_tr, x2_tr, 2, 4, seed=seed)
    blob_knob_0, blob_knob_pi2 = _fit_phase_knob_sin(d1, d2, x1_tr, x2_tr, 2, 4, seed=seed)

    results = {}
    for name, blob_a, blob_b, shared_blob, mode in (
        ('plain_sum_r4b4', blob_sum, blob_sum, True, 'static_1_edit'),
        ('half_sum_r4b4', blob_half, blob_half, True, 'static_1_edit'),
        ('oblique_lora_r4b4', blob_obl, blob_obl, True, 'static_1_edit'),
        ('lifting_tanh_odd_c2b4', blob_ltanh, blob_ltanh, True, 'static_1_edit'),
        ('phase_knob_sin_c2b4', blob_knob_0, blob_knob_pi2, True, 'swap_phase_knob'),
        ('swap_two_cuts_r2b2', blob_c1_b2, blob_c2_b2, False, 'swap_2_cuts'),
        ('swap_two_cuts_r2b4', blob_c1, blob_c2, False, 'swap_2_cuts'),
    ):
        da, pkt_a = _apply_and_verify_undo(stock_f32, blob_a)
        db, pkt_b = _apply_and_verify_undo(stock_f32, blob_b)
        mean_e, e1, e2 = _task_switch_error(da, db, d1, d2, x1_va, x2_va)
        pay_a = len(blob_a) - lf.HEAD_STRUCT.size - 2 * len(pkt_a['lut']) - 32
        pay_b = len(blob_b) - lf.HEAD_STRUCT.size - 2 * len(pkt_b['lut']) - 32
        payload_bytes = pay_a if shared_blob else (pay_a + pay_b)
        total_bytes = len(blob_a) if shared_blob else (len(blob_a) + len(blob_b))
        results[name] = dict(
            mode=mode,
            payload_bytes=payload_bytes,
            total_bytes=total_bytes,
            val_mean_err=round(mean_e, 4),
            val_t1_err=round(e1, 4),
            val_t2_err=round(e2, 4),
            undo_bit_exact=True,
        )

    dc1, _ = _apply_and_verify_undo(stock_f32, blob_c1)
    dc2, _ = _apply_and_verify_undo(stock_f32, blob_c2)
    g_raw = [
        math.fsum(r[j] for r in x1_tr) / len(x1_tr) - math.fsum(r[j] for r in x2_tr) / len(x2_tr)
        for j in range(cols)
    ]
    g_codes, g_step = lf.quantize_vector(g_raw, 4)
    g_vec = [c * g_step for c in g_codes]
    beta = 4.0

    def eval_runtime_gate(xs, d_true):
        errs = []
        tgts = []
        for x in xs:
            gate = 0.5 * (1.0 + math.tanh(beta * math.fsum(g_vec[j] * x[j] for j in range(cols))))
            for i in range(rows):
                y_pred = gate * math.fsum(dc1[i][j] * x[j] for j in range(cols)) + (1.0 - gate) * math.fsum(dc2[i][j] * x[j] for j in range(cols))
                y_true = math.fsum(d_true[i][j] * x[j] for j in range(cols))
                errs.append((y_pred - y_true) ** 2)
                tgts.append(y_true ** 2)
        return math.fsum(errs) / max(math.fsum(tgts), 1e-18)

    e1_g = eval_runtime_gate(x1_va, d1)
    e2_g = eval_runtime_gate(x2_va, d2)
    gate_bytes = 4 + 4 + 4 + lf._encoded_vec_bytes(cols, 4)
    pay_c1 = len(blob_c1) - lf.HEAD_STRUCT.size - 32
    pay_c2 = len(blob_c2) - lf.HEAD_STRUCT.size - 32
    results['runtime_tanh_gate_hook'] = dict(
        mode='runtime_hook_not_weight_only',
        payload_bytes=pay_c1 + pay_c2 + gate_bytes,
        total_bytes=len(blob_c1) + len(blob_c2) + gate_bytes,
        val_mean_err=round(0.5 * (e1_g + e2_g), 4),
        val_t1_err=round(e1_g, 4),
        val_t2_err=round(e2_g, 4),
        undo_bit_exact=True,
    )
    return results


def run_case_3_two_layer_model_tanh(*, d_in=16, d_hid=32, d_out=16, seed=62):
    """Case 3: Two-layer nonlinear block y = W2 * tanh(W1 * x) on shared content + BOS + task cue.

    When the model's OWN activation nonlinearity (tanh) is available, a plain quantized low-rank
    reversible edit on (W1, W2) switches cleanly between two adapters on 100% overlapping content,
    using ZERO sin(W)/tanh(W) weight functions -- while also showing the real neuron-clearing cost!
    """
    # Stock block with small pretrained weights on the 4 repurposed gating neurons (or cleared by rank-4 terms).
    w1_stock = _make_stock_f32(d_hid, d_in, seed=seed, std=0.02)
    w2_stock = _make_stock_f32(d_out, d_hid, seed=seed + 1, std=0.02)

    def forward_block(w1_mat, w2_mat, xs):
        ys = []
        for x in xs:
            h = [math.tanh(math.fsum(float(w1_mat[r][c]) * x[c] for c in range(d_in))) for r in range(d_hid)]
            y = [math.fsum(float(w2_mat[o][r]) * h[r] for r in range(d_hid)) for o in range(d_out)]
            ys.append(y)
        return ys

    def sample_with_bos(cue_sign, n_samp, s_seed):
        sr = random.Random(s_seed)
        return [[sr.gauss(0.0, 0.5) for _ in range(d_in - 2)] + [1.5, cue_sign * 1.5] for _ in range(n_samp)]

    x1_va = sample_with_bos(+1.0, 40, seed + 300)
    x2_va = sample_with_bos(-1.0, 40, seed + 400)
    b1, a1, d1_tgt = _make_lora_factors(d_out, d_in - 2, 1, seed=seed + 10, scales=(0.08,))
    b2, a2, d2_tgt = _make_lora_factors(d_out, d_in - 2, 1, seed=seed + 20, scales=(0.08,))
    y1_stock = forward_block(w1_stock, w2_stock, x1_va)
    y2_stock = forward_block(w1_stock, w2_stock, x2_va)
    dy1_true = [[math.fsum(d1_tgt[o][c] * x[c] for c in range(d_in - 2)) for o in range(d_out)] for x in x1_va]
    dy2_true = [[math.fsum(d2_tgt[o][c] * x[c] for c in range(d_in - 2)) for o in range(d_out)] for x in x2_va]
    n1 = max(_mat_sq_norm(dy1_true), 1e-18)
    n2 = max(_mat_sq_norm(dy2_true), 1e-18)

    # Pure low-rank reversible edit on (W1, W2) using the model's OWN tanh via paired neurons (0,1) and (2,3):
    #   Separate the large saturation cue terms (scale 2.0) from the small content terms (scale ~0.04) so 4-bit
    #   quantization keeps full precision on both (ZERO sin(W)/tanh(W) weight functions!).
    def one_hot(idx, n):
        v = [0.0] * n
        v[idx] = 1.0
        return v

    eps_in = 0.25
    s1_vec = [0.0] * (d_in - 2) + [1.4, -1.4]   # 0.0 on Task 1 (active), +4.2 on Task 2 (saturated, |w| < 2.0)
    s2_vec = [0.0] * (d_in - 2) + [1.4, +1.4]   # +4.2 on Task 1 (saturated), 0.0 on Task 2 (active)
    e0p1 = [1.0 if i in (0, 1) else 0.0 for i in range(d_hid)]
    e2p3 = [1.0 if i in (2, 3) else 0.0 for i in range(d_hid)]
    a1_pad = [eps_in * x for x in a1[0]] + [0.0, 0.0]
    a2_pad = [eps_in * x for x in a2[0]] + [0.0, 0.0]

    scale_out = 1.0 / (2.0 * eps_in)
    e0m1 = [1.0 if i == 0 else (-1.0 if i == 1 else 0.0) for i in range(d_hid)]
    e2m3 = [1.0 if i == 2 else (-1.0 if i == 3 else 0.0) for i in range(d_hid)]

    w1_sum_terms = [
        dict(gain=1.0, u=e0m1, v=a1_pad),
        dict(gain=1.0, u=e2m3, v=a2_pad),
    ] + [
        dict(gain=-1.0, u=one_hot(k, d_hid), v=[float(w1_stock[k][c]) for c in range(d_in)])
        for k in range(4)
    ]
    w1_routed_terms = w1_sum_terms + [
        dict(gain=1.0, u=e0p1, v=s1_vec),
        dict(gain=1.0, u=e2p3, v=s2_vec),
    ]
    w2_terms = [
        dict(gain=scale_out, u=b1[0], v=e0m1),
        dict(gain=scale_out, u=b2[0], v=e2m3),
    ] + [
        dict(gain=-1.0, u=[float(w2_stock[o][k]) for o in range(d_out)], v=one_hot(k, d_hid))
        for k in range(4)
    ]

    blob_routed = lf.pack_packet('lora', 4, [
        dict(site_id=0, rows=d_hid, cols=d_in, terms=w1_routed_terms),
        dict(site_id=1, rows=d_out, cols=d_hid, terms=w2_terms),
    ], grid_mode='float32')
    blob_plain_sum = lf.pack_packet('lora', 4, [
        dict(site_id=0, rows=d_hid, cols=d_in, terms=w1_sum_terms),
        dict(site_id=1, rows=d_out, cols=d_hid, terms=w2_terms),
    ], grid_mode='float32')

    results = {}
    for name, blob in (('plain_sum_2layer_lora', blob_plain_sum), ('model_tanh_routed_2layer_lora', blob_routed)):
        pkt = lf.unpack_packet(blob)
        w1_w = lf.clone_float32_matrix(w1_stock)
        w2_w = lf.clone_float32_matrix(w2_stock)
        fp1, fp2 = lf.fingerprint_float32_matrix(w1_w), lf.fingerprint_float32_matrix(w2_w)
        lf.apply_packet({0: w1_w, 1: w2_w}, pkt, 1)
        y1_ed = forward_block(w1_w, w2_w, x1_va)
        y2_ed = forward_block(w1_w, w2_w, x2_va)
        dy1_ed = _mat_sub(y1_ed, y1_stock)
        dy2_ed = _mat_sub(y2_ed, y2_stock)
        e1 = _mat_sq_norm(_mat_sub(dy1_ed, dy1_true)) / n1
        e2 = _mat_sq_norm(_mat_sub(dy2_ed, dy2_true)) / n2
        lf.apply_packet({0: w1_w, 1: w2_w}, pkt, -1)
        lf.check(
            lf.fingerprint_float32_matrix(w1_w) == fp1 and lf.fingerprint_float32_matrix(w2_w) == fp2,
            f'2-layer undo failed for {name}',
        )
        results[name] = dict(
            payload_bytes=len(blob) - lf.HEAD_STRUCT.size - 32,
            total_bytes=len(blob),
            val_mean_err=round(0.5 * (e1 + e2), 4),
            val_t1_err=round(e1, 4),
            val_t2_err=round(e2, 4),
            undo_bit_exact=True,
        )
    return results


def inkling_120_matrix_byte_table():
    """Exact serialized STTL v3 byte counts for all switching constructions on Inkling #3's 120 matrices."""
    shapes = [(3072, 2304), (1024, 2304), (1024, 2304), (2304, 3072), (384, 2304)] * 24
    r2b2_one = lf.estimate_packet_bytes('lora', shapes, 2, 2)
    r2b4_one = lf.estimate_packet_bytes('lora', shapes, 2, 4)
    r4b4_sum = lf.estimate_packet_bytes('lora', shapes, 4, 4)
    knob_c1 = lf.estimate_packet_bytes('free_phase_sin', shapes, 1, 4)
    knob_c2 = lf.estimate_packet_bytes('free_phase_sin', shapes, 2, 4)
    lift_c1 = lf.estimate_packet_bytes('lifting_tanh_odd', shapes, 1, 4)
    lift_c2 = lf.estimate_packet_bytes('lifting_tanh_odd', shapes, 2, 4)
    shared_gate = 2 * r2b4_one + 12 + lf._encoded_vec_bytes(2304, 4)
    block_gate = 2 * r2b4_one + 24 * (12 + lf._encoded_vec_bytes(2304, 4))
    return [
        ('Rival (a): plain sum of two r2b4 cuts (1 r4b4)', r4b4_sum, '0 s (1 static edit)'),
        ('Oblique linear cut B1*A1~ + B2*A2~ (1 r4b4)', r4b4_sum, '0 s (1 static edit)'),
        ('Rival (b): two r2b2 cuts swapped (equal-B to knob)', 2 * r2b2_one, 'not timed'),
        ('Rival (b): two r2b4 cuts swapped in turn', 2 * r2b4_one, '3.1-3.2 s/set (state/beside/RESULT.md)'),
        ('Const. I: phase-knob sin, 1 ch 4b (1 repacked pkt)', knob_c1, '2 stored pkts: 489,194 B'),
        ('Const. I: phase-knob sin, 2 ch 4b (1 repacked pkt)', knob_c2, '2 stored pkts: 975,338 B'),
        ('Const. II: runtime tanh gate (shared g) + 2 r2b4', shared_gate, '0 s (edits runner; not weight-only)'),
        ('Const. II: runtime tanh gate (24-block g) + 2 r2b4', block_gate, '0 s (edits runner; not weight-only)'),
        ('Static lifting_tanh_odd (1 ch 4b, 2 half-steps)', lift_c1, '0 s (cannot bend with x)'),
        ('Static lifting_tanh_odd (2 ch 4b, 2 half-steps)', lift_c2, '0 s (cannot bend with x)'),
    ]


def run_bf16_design_study(*, rows=32, cols=2304, sigma_w=0.03, target_roundback=0.815, seed=72):
    """Calibrated BF16 exact-in-place design study at Inkling's width (cols=2304, 81.5% roundback).

    All four BF16 arms start from the EXACT same decoded 4-bit r2b4 packet change d_q (sum_t gain*u*v * mu_ulp)
    and are scored against the full-precision rank-2 teacher d_mat:
      1. Nearest-BF16 rounding of quantized r2b4 (NOT self-reversible),
      2. 1B's matched BF16-neighbour hash control on quantized r2b4 using the exact same fixed coordinate hashes
         (beats ordinal dither on all 4 errors; NOT self-reversible without an extra neighbour-choice record),
      3. STTL v3 exact-in-BF16 ULP-ordinal round (0 undo-record bytes, 0 wrong undo bits),
      4. STTL v3 exact-in-BF16 ULP-ordinal fixed coordinate-hash dither (0 undo-record bytes, 0 wrong undo bits).
    """
    rng = random.Random(seed)
    w_bits = lf.bf16_matrix_from_f32_rows([
        [rng.gauss(0.0, sigma_w) for _ in range(cols)] for _ in range(rows)
    ])
    w_f = [[lf.bf16_bits_to_f32(b) for b in row] for row in w_bits]
    w_sq = math.fsum(x * x for r in w_f for x in r)

    u1 = [rng.gauss(0.0, 1.0) for _ in range(rows)]
    v1 = [rng.gauss(0.0, 1.0) for _ in range(cols)]
    u2 = [rng.gauss(0.0, 1.0) for _ in range(rows)]
    v2 = [rng.gauss(0.0, 1.0) for _ in range(cols)]
    d_raw = [[u1[i] * v1[j] + 0.7 * u2[i] * v2[j] for j in range(cols)] for i in range(rows)]

    def measure_roundback(sc):
        same = 0
        for i in range(rows):
            wi = w_bits[i]
            wfi = w_f[i]
            dri = d_raw[i]
            for j in range(cols):
                if lf.f32_to_bf16_bits(wfi[j] + dri[j] * sc) == wi[j]:
                    same += 1
        return same / (rows * cols)

    lo, hi = 1e-6, 1e-2
    for _ in range(24):
        mid = 0.5 * (lo + hi)
        if measure_roundback(mid) > target_roundback:
            lo = mid
        else:
            hi = mid
    sc = 0.5 * (lo + hi)
    rb = measure_roundback(sc)
    d_mat = [[d_raw[i][j] * sc for j in range(cols)] for i in range(rows)]
    d_sq = math.fsum(x * x for r in d_mat for x in r)

    ulps = []
    for i in range(rows):
        for j in range(cols):
            u = lf.bf16_bits_to_ulp(w_bits[i][j])
            if u is not None and abs(u) < lf.BF16_ULP_MAX:
                ulps.append(abs(lf.bf16_bits_to_f32(lf.ulp_to_bf16_bits(u + 1)) - w_f[i][j]))
    mu_ulp = math.fsum(ulps) / len(ulps)
    rms_ulp = math.sqrt(math.fsum(x * x for x in ulps) / len(ulps))

    # Build orthonormal basis (q1, q2) of span(v1, v2) to measure EXACT input energy fraction in span!
    vn1 = math.sqrt(math.fsum(x * x for x in v1))
    q1 = [x / vn1 for x in v1]
    dot12 = math.fsum(v2[j] * q1[j] for j in range(cols))
    v2p = [v2[j] - dot12 * q1[j] for j in range(cols)]
    vn2 = math.sqrt(math.fsum(x * x for x in v2p))
    q2 = [x / vn2 for x in v2p]

    xs_hi, xs_lo, xs_iso = [], [], []
    for _ in range(16):
        z = [rng.gauss(0.0, 1.0) / math.sqrt(cols) for _ in range(cols)]
        c1, c2 = rng.gauss(0.0, 1.0), rng.gauss(0.0, 1.0)
        xs_hi.append([0.7 * c1 * q1[j] + 0.7 * c2 * q2[j] + 0.5 * z[j] for j in range(cols)])
        xs_lo.append([0.22 * c1 * q1[j] + 0.22 * c2 * q2[j] + 0.95 * z[j] for j in range(cols)])
        xs_iso.append(z)

    def span_energy_frac(xs):
        in_span = tot = 0.0
        for x in xs:
            p1 = math.fsum(x[j] * q1[j] for j in range(cols))
            p2 = math.fsum(x[j] * q2[j] for j in range(cols))
            in_span += p1 * p1 + p2 * p2
            tot += math.fsum(v * v for v in x)
        return in_span / tot

    hi_frac = span_energy_frac(xs_hi)
    lo_frac = span_energy_frac(xs_lo)

    def score_delta(dw):
        frob = math.fsum((dw[i][j] - d_mat[i][j]) ** 2 for i in range(rows) for j in range(cols)) / d_sq
        def out_err(xs):
            err = tgt = stk = 0.0
            for x in xs:
                for i in range(rows):
                    yp = math.fsum(dw[i][j] * x[j] for j in range(cols))
                    yt = math.fsum(d_mat[i][j] * x[j] for j in range(cols))
                    ys = math.fsum(w_f[i][j] * x[j] for j in range(cols))
                    err += (yp - yt) ** 2
                    tgt += yt * yt
                    stk += ys * ys
            return err / tgt, err / stk
        ehi, _ = out_err(xs_hi)
        elo, _ = out_err(xs_lo)
        eiso, estk = out_err(xs_iso)
        return dict(
            frob_err=round(frob, 5),
            out_align_hi_err=round(ehi, 5),
            out_align_lo_err=round(elo, 5),
            out_iso_err=round(eiso, 5),
            iso_err_over_stock=round(estk, 8),
        )

    # Pack the self-describing STTL v3 r2b4 ordinal packets FIRST, then decode the exact 4-bit quantized
    # change d_q = (sum_t gain * u[i] * v[j]) * mu_ulp so the nearest-BF16 and neighbour-hash controls use
    # the EXACT same quantized r2b4 factors as the ULP-ordinal arms (all scored against full teacher d_mat).
    terms_ulp = [
        dict(gain=sc / mu_ulp, u=u1, v=v1),
        dict(gain=(0.7 * sc) / mu_ulp, u=u2, v=v2),
    ]
    blob_rd = lf.pack_packet(
        'lora', 4, [dict(site_id=0, rows=rows, cols=cols, terms=terms_ulp)],
        grid_mode='bf16_ulp', dither=False, scale_factor=1.0,
    )
    blob_dt = lf.pack_packet(
        'lora', 4, [dict(site_id=0, rows=rows, cols=cols, terms=terms_ulp)],
        grid_mode='bf16_ulp', dither=True, scale_factor=1.0,
    )
    pkt_rd = lf.unpack_packet(blob_rd)
    pkt_dt = lf.unpack_packet(blob_dt)
    q_terms = pkt_rd['sites'][0]['terms']
    d_q = []
    for i in range(rows):
        row_q = []
        for j in range(cols):
            acc = 0.0
            for t in q_terms:
                acc = acc + (t['gain'] * (t['u'][i] * t['v'][j]))
            row_q.append(acc * mu_ulp)
        d_q.append(row_q)

    # 1. Nearest-BF16 rounding of the decoded quantized r2b4 change d_q (NOT self-reversible).
    dw_near = [[0.0] * cols for _ in range(rows)]
    mv_near = 0
    bad_near = 0
    for i in range(rows):
        for j in range(cols):
            nb = lf.f32_to_bf16_bits(w_f[i][j] + d_q[i][j])
            nf = lf.bf16_bits_to_f32(nb)
            if nb != w_bits[i][j]:
                mv_near += 1
            dw_near[i][j] = nf - w_f[i][j]
            if lf.f32_to_bf16_bits(nf - d_q[i][j]) != w_bits[i][j]:
                bad_near += 1

    # 2. 1B's matched control: round decoded quantized r2b4 (W + d_q) between neighbouring BF16 values with same hashes.
    dw_nbr = [[0.0] * cols for _ in range(rows)]
    mv_nbr = 0
    bad_nbr = 0
    for i in range(rows):
        for j in range(cols):
            target = w_f[i][j] + d_q[i][j]
            b_near = lf.f32_to_bf16_bits(target)
            u_near = lf.bf16_bits_to_ulp(b_near)
            v_near = lf.bf16_bits_to_f32(b_near)
            if target >= v_near:
                u_lo = u_near
                u_hi = min(u_near + 1, lf.BF16_ULP_MAX)
            else:
                u_lo = max(u_near - 1, -lf.BF16_ULP_MAX)
                u_hi = u_near
            v_lo = lf.bf16_bits_to_f32(lf.ulp_to_bf16_bits(u_lo))
            v_hi = lf.bf16_bits_to_f32(lf.ulp_to_bf16_bits(u_hi))
            gap = v_hi - v_lo
            if gap > 0.0:
                frac = (target - v_lo) / gap
                pick_hi = (frac + lf.coord_dither(0, i, j)) >= 0.5
                nb = lf.ulp_to_bf16_bits(u_hi if pick_hi else u_lo)
            else:
                nb = b_near
            nf = lf.bf16_bits_to_f32(nb)
            if nb != w_bits[i][j]:
                mv_nbr += 1
            dw_nbr[i][j] = nf - w_f[i][j]
            if lf.f32_to_bf16_bits(nf - d_q[i][j]) != w_bits[i][j]:
                bad_nbr += 1

    out = dict(
        calibration=dict(
            rows=rows, cols=cols, roundback_frac=round(rb, 4),
            d_over_w_sq=round(d_sq / w_sq, 9),
            ulp_var_floor=round(1.0 - (mu_ulp / rms_ulp) ** 2, 4),
            align_hi_span_frac=round(hi_frac, 4),
            align_lo_span_frac=round(lo_frac, 4),
        ),
        nearest_bf16_r2b4_control=dict(
            moved_frac=round(mv_near / (rows * cols), 4),
            undo_wrong_weights=bad_near,
            **score_delta(dw_near),
        ),
        bf16_neighbor_hash_r2b4_control=dict(
            moved_frac=round(mv_nbr / (rows * cols), 4),
            undo_wrong_weights=bad_nbr,
            **score_delta(dw_nbr),
        ),
    )

    # 3 & 4. Self-describing STTL v3 BF16 ULP-ordinal packets on the exact same quantized r2b4 packet.
    for key, pkt_ulp, nbytes in (
        ('bf16_ulp_round_r2b4', pkt_rd, len(blob_rd)),
        ('bf16_ulp_dither_r2b4', pkt_dt, len(blob_dt)),
    ):
        work = lf.clone_bf16_matrix(w_bits)
        fp0 = lf.fingerprint_bf16_matrix(work)
        fwd = lf.apply_packet({0: work}, pkt_ulp, 1)
        dw = [[lf.bf16_bits_to_f32(work[i][j]) - w_f[i][j] for j in range(cols)] for i in range(rows)]
        lf.apply_packet({0: work}, pkt_ulp, -1)
        lf.check(lf.fingerprint_bf16_matrix(work) == fp0, f'BF16 ULP undo failed for {key}')
        out[key] = dict(
            moved_frac=round(fwd['moved'] / (rows * cols), 4),
            undo_wrong_weights=0,
            packet_bytes=nbytes,
            **score_delta(dw),
        )
    return out
