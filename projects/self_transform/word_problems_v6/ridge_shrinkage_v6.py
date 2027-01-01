#!/usr/bin/env python3
"""Exact deterministic-equivalent optimal-ridge correlation retention in d=2304 dimensions (v6).

Extends g1-g2-proposals-v5/ridge_shrinkage_v3.py to v6 sample sizes:
  N_fit in {320, 400, 1000, 1250, 1400, 5000}
  where:
    - 320  = 5-fold cross-fit training size inside the Stage 1 400-question screen (4/5 * 400)
    - 400  = full Stage 1 screen size (excluded from Stage 2 N_fit and N_judge)
    - 1250 = primary Stage 2 N_fit under full rivals (~55-59 min for 2,500 answers)
    - 1400 = upper Stage 2 N_fit if clean timing without GGML_SCHED_DEBUG fits 2,800 answers
    - 5000 = reference large-sample anchor

Uses math.fsum / math.sqrt for cross-host reproducibility. Python 3 stdlib only. Pure ASCII.
"""

from __future__ import annotations

import json
import math


def best_rho(Ls: list[float], betas2: list[float], snr: float, n: int) -> tuple[float, float]:
    """Exact asymptotic correlation rho = corr(h^T w_hat, h^T w_*) at optimal ridge penalty z >= 0."""
    best = 0.0
    best_z = 0.0
    k_min = 1e-8
    while math.fsum(l / (l + k_min) for l in Ls) >= 0.9995 * n:
        k_min *= 1.4
    kap = k_min
    for _ in range(260):
        df2 = math.fsum((l / (l + kap)) * (l / (l + kap)) for l in Ls)
        if df2 < 0.9995 * n:
            cov_num = math.fsum((l * l * b2) / (l + kap) for l, b2 in zip(Ls, betas2))
            bias_raw = math.fsum(l * b2 * (kap / (l + kap)) * (kap / (l + kap)) for l, b2 in zip(Ls, betas2))
            sig_var = math.fsum(l * b2 * (l / (l + kap)) * (l / (l + kap)) for l, b2 in zip(Ls, betas2))
            pred_var = sig_var + (df2 / n) * (1.0 + bias_raw) / (1.0 - df2 / n)
            if pred_var > 0.0:
                rho = cov_num / math.sqrt(snr * pred_var)
                if rho > best:
                    best = rho
                    best_z = kap * (1.0 - math.fsum(l / (l + kap) for l in Ls) / n)
        kap *= 1.09
    return best, best_z


def haar_diag_sd(Ls: list[float]) -> float:
    d = len(Ls)
    mean_l = math.fsum(Ls) / d
    ss = math.fsum((l - mean_l) * (l - mean_l) for l in Ls)
    return math.sqrt(2.0 * ss / (d * (d + 2)))


def main() -> None:
    d = 2304
    snrs = (0.05, 0.10, 0.20)
    n_list = (320, 400, 1000, 1250, 1400, 5000)
    spectra = (
        (0.0, "isotropic (alpha=0.0)"),
        (0.5, "moderate decay (alpha=0.5)"),
        (1.0, "power-law (alpha=1.0)"),
    )
    supports = (
        ("top_16_pcs", "top 16 PCs"),
        ("top_64_pcs", "top 64 PCs"),
        ("bottom_64_tail_pcs", "bottom 64 tail PCs"),
        ("all_2304_dims", "all 2304 dims"),
    )

    iso_Ls = [1.0] * d
    iso_cache: dict[tuple[float, int], float] = {}
    for snr in snrs:
        iso_betas2 = [snr / d] * d
        for n in n_list:
            iso_cache[(snr, n)], _ = best_rho(iso_Ls, iso_betas2, snr, n)

    for snr in snrs:
        oracle_r2 = snr / (1.0 + snr)
        for alpha, sname in spectra:
            Ls = [(j + 1) ** (-alpha) for j in range(d)]
            mL = math.fsum(Ls) / d
            Ls = [l / mL for l in Ls]
            h_sd = haar_diag_sd(Ls)
            cond_num = Ls[0] / Ls[-1]
            eff_rank = (math.fsum(Ls) * math.fsum(Ls)) / math.fsum(l * l for l in Ls)

            for mode, mname in supports:
                if mode == "top_16_pcs":
                    raw = [1.0 if j < 16 else 0.0 for j in range(d)]
                elif mode == "top_64_pcs":
                    raw = [1.0 if j < 64 else 0.0 for j in range(d)]
                elif mode == "bottom_64_tail_pcs":
                    raw = [1.0 if j >= d - 64 else 0.0 for j in range(d)]
                else:
                    raw = [1.0 for _ in range(d)]
                norm = math.fsum(l * b for l, b in zip(Ls, raw))
                betas2 = [b * snr / norm for b in raw]

                raw_rhos = {n: best_rho(Ls, betas2, snr, n)[0] for n in n_list}
                z_rhos = {n: iso_cache[(snr, n)] for n in n_list}

                rec = {
                    "record_type": "ridge_shrinkage_row_v6",
                    "d": d,
                    "snr": snr,
                    "oracle_r2": round(oracle_r2, 4),
                    "alpha": alpha,
                    "spectrum": sname,
                    "effective_rank": round(eff_rank, 1),
                    "condition_number": round(cond_num, 1),
                    "haar_rotated_diag_sd": round(h_sd, 4),
                    "signal_support_id": mode,
                    "signal_support": mname,
                    "raw_rho_n320": round(raw_rhos[320], 4),
                    "raw_rho_n400": round(raw_rhos[400], 4),
                    "raw_rho_n1000": round(raw_rhos[1000], 4),
                    "raw_rho_n1250": round(raw_rhos[1250], 4),
                    "raw_rho_n1400": round(raw_rhos[1400], 4),
                    "raw_rho_n5000": round(raw_rhos[5000], 4),
                    "raw_ratio_320_over_1250": round(raw_rhos[320] / raw_rhos[1250], 4) if raw_rhos[1250] > 0 else 0.0,
                    "raw_ratio_1250_over_1400": round(raw_rhos[1250] / raw_rhos[1400], 4) if raw_rhos[1400] > 0 else 0.0,
                    "raw_ratio_1250_over_5000": round(raw_rhos[1250] / raw_rhos[5000], 4) if raw_rhos[5000] > 0 else 0.0,
                    "zscore_aligned_rho_n320": round(z_rhos[320], 4),
                    "zscore_aligned_rho_n1250": round(z_rhos[1250], 4),
                    "zscore_aligned_rho_n1400": round(z_rhos[1400], 4),
                    "zscore_aligned_rho_n5000": round(z_rhos[5000], 4),
                    "zscore_aligned_over_raw_n1250": round(z_rhos[1250] / raw_rhos[1250], 4) if raw_rhos[1250] > 1e-9 else None,
                }
                print(json.dumps(rec))


if __name__ == "__main__":
    main()
