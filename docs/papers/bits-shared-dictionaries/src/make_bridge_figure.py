#!/usr/bin/env python3
"""Generate publication-grade vector figure fig-bridge-a08.pdf directly from
projects/shared-dictionary-bridge/receipts/bridge_results.json.
"""
from __future__ import annotations

import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
GAMMA = HERE.parent.parent.parent.parent
RECEIPT = GAMMA / "projects/shared-dictionary-bridge/receipts/bridge_results.json"


def main() -> None:
    data = json.loads(RECEIPT.read_text(encoding="utf-8"))
    by_id = {a["arm_id"]: a for a in data["arms"]}

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 8.4,
        "axes.titlesize": 9.1,
        "axes.labelsize": 8.2,
        "xtick.labelsize": 7.5,
        "ytick.labelsize": 7.5,
        "legend.fontsize": 7.0,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    fig, axes = plt.subplots(1, 3, figsize=(10.4, 3.45), constrained_layout=True)

    blue = "#174F85"
    red = "#B8293D"
    teal = "#1B7A6E"
    amber = "#C47A1A"
    light_red = "#F8E6E9"

    # --- Panel A: Entry count vs Held-Out Selective-Read Cost ---
    ax = axes[0]
    ax.axvspan(58, 71.5, color=light_red, alpha=0.88, zorder=0)
    ax.axvline(71.5, color=red, linestyle="--", linewidth=1.1, zorder=2)
    ax.text(64.8, 2240, "Lean 4\nrefutes\nK ≤ 71", color=red, fontsize=7.4,
            fontweight="bold", ha="center", va="center")

    curve_ids = ["min_alt_72", "read_opt_auto", "read_opt_96", "read_opt_128"]
    ck = [by_id[i]["K"] for i in curve_ids]
    eff_all = [by_id[i]["heldout"]["dense"]["eff_dc"] for i in curve_ids]
    eff_k1 = [by_id[i]["heldout"]["dense_by_bucket"]["k1"]["eff_dc"] for i in curve_ids]
    eff_k46 = [by_id[i]["heldout"]["dense_by_bucket"]["k4_6"]["eff_dc"] for i in curve_ids]

    ax.plot(ck, eff_all, "-o", color=blue, linewidth=1.8, markersize=5, label="All held-out (mean)", zorder=4)
    ax.plot(ck, eff_k1, "--s", color=teal, linewidth=1.3, markersize=4.2, label="k = 1 cold reads", zorder=3)
    ax.plot(ck, eff_k46, ":^", color=amber, linewidth=1.4, markersize=4.5, label="k = 4..6 reads", zorder=3)

    min_ex = by_id["min_exact_72"]
    ax.scatter([72], [min_ex["heldout"]["dense"]["eff_dc"]], color=red, marker="D", s=46,
               zorder=5, label="Min-Exact (K=72)")
    ax.annotate("Min-Exact (72)\n1,871 B", xy=(72.4, min_ex["heldout"]["dense"]["eff_dc"]),
                xytext=(84, 1935), fontsize=7.0, color=red, fontweight="bold",
                arrowprops=dict(arrowstyle="->", color=red, lw=0.9))
    ax.annotate("Min-Alt (72): 1,540 B\nRead-Opt (75): 1,524 B",
                xy=(75.2, by_id["read_opt_auto"]["heldout"]["dense"]["eff_dc"] - 8),
                xytext=(82, 1320), fontsize=6.8, color=blue,
                arrowprops=dict(arrowstyle="->", color=blue, lw=0.9))

    ax.set_xlim(58, 134)
    ax.set_ylim(950, 3050)
    ax.set_xlabel("Dictionary entries K (W2_cap160)")
    ax.set_ylabel("Held-out dense eff_dc (bytes)")
    ax.set_title("(A) Entry minimum vs. read cost")
    ax.legend(loc="upper right", ncol=1, frameon=True, framealpha=0.95, edgecolor="#dddddd")
    ax.grid(axis="y", alpha=0.25)

    # --- Panel B: Whole-Archive Stored Bytes & Dictionary Table Overhead ---
    ax = axes[1]
    order = ["min_exact_72", "min_alt_72", "read_opt_auto", "read_opt_96", "read_opt_128"]
    labels_short = ["Min-Ex\n(72)", "Min-Alt\n(72)", "Auto\n(75)", "Opt\n(96)", "Opt\n(128)"]
    x = np.arange(len(order))
    st_vals = [by_id[i]["stored_bytes"] for i in order]
    dt_vals = [by_id[i]["dict_table_bytes"] for i in order]
    pl_vals = [st_vals[j] - dt_vals[j] for j in range(len(order))]

    ax.bar(x, pl_vals, width=0.58, color="#C9D8E8", edgecolor=blue, linewidth=0.7, label="Dir + Huff + chunks")
    ax.bar(x, dt_vals, width=0.58, bottom=pl_vals, color=blue, edgecolor=blue, linewidth=0.7, label="Dictionary table")
    for j, tot in enumerate(st_vals):
        ax.text(x[j], tot + 95, f"{tot:,}", ha="center", va="bottom",
                fontsize=7.0, fontweight="bold" if j == 4 else "normal")

    ax.set_xticks(x)
    ax.set_xticklabels(labels_short)
    ax.set_ylim(0, 8850)
    ax.set_ylabel("Total stored archive bytes")
    ax.set_title("(B) Archive storage (raw = 10,367 B)")
    ax.legend(loc="upper right", frameon=True, framealpha=0.95, edgecolor="#dddddd")
    ax.grid(axis="y", alpha=0.25)

    # --- Panel C: Compiled C11 Cold & Warm Decode Latency (p50) ---
    ax = axes[2]
    w = 0.35
    c_vals = [by_id[i]["c11_heldout"]["cold_p50_us"] for i in order]
    w_vals = [by_id[i]["c11_heldout"]["warm_p50_us"] for i in order]
    ax.bar(x - w / 2, c_vals, width=w, color=blue, label="Cold C11 p50")
    ax.bar(x + w / 2, w_vals, width=w, color=teal, label="Warm C11 p50")
    for j in range(len(order)):
        ax.text(x[j] - w / 2, c_vals[j] + 0.06, f"{c_vals[j]:.2f}", ha="center", va="bottom", fontsize=6.6, color=blue)
        ax.text(x[j] + w / 2, w_vals[j] + 0.06, f"{w_vals[j]:.2f}", ha="center", va="bottom", fontsize=6.6, color=teal)

    ax.set_xticks(x)
    ax.set_xticklabels(labels_short)
    ax.set_ylim(0, 3.85)
    ax.set_ylabel("Median decode latency (μs / session)")
    ax.set_title("(C) Compiled C11 latency (120 held-out)")
    ax.legend(loc="upper right", frameon=True, framealpha=0.95, edgecolor="#dddddd")
    ax.grid(axis="y", alpha=0.25)

    out_pdf = HERE / "fig-bridge-a08.pdf"
    fig.savefig(out_pdf, bbox_inches="tight")
    print(f"Wrote {out_pdf}")


if __name__ == "__main__":
    main()
