"""Optional three-panel rendering of the frozen scatter for easier visual inspection."""

import json
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import spearmanr

rows = json.load(open("first/points.json"))
fig, axs = plt.subplots(1, 3, figsize=(12, 4.8), sharey=True)
fig.subplots_adjust(left=0.075, right=0.98, bottom=0.25, top=0.745, wspace=0.12)
for ax, k, name, color in zip(
    axs,
    ("B2", "B3", "C"),
    ("Fixed Walsh", "Frozen at fork", "Evolving"),
    ("#127575", "#ac5a16", "#5e42b3"),
):
    x, y = np.array([(x, y) for _, a, x, y in rows if a == k]).T
    ax.set_xscale("log")
    ax.set_xlim(0.001, 1.1)
    ax.set_ylim(-0.4, 2.2)
    ax.set_xticks([0.001, 0.01, 0.1, 1], [".001", ".01", ".1", "1"])
    ax.set_yticks([0, 0.5, 1, 1.5, 2], ["0", "50", "100", "150", "200"])
    ax.spines[:].set_visible(False)
    ax.grid(axis="y", color="#e1e6ec")
    for y0 in [0, 1]:
        ax.axhline(y0, color="#94a9b6", lw=0.8)
    ax.scatter(x, y, s=9, color=color, alpha=0.53, edgecolors="none", zorder=3)
    ax.tick_params(length=0, labelsize=9, pad=5)
    ax.set_title(
        f"{name}    ρ = {spearmanr(x, y).statistic:.3f}",
        loc="left",
        color=color,
        fontsize=12,
    )
axs[0].set_ylabel("Reset Adam loss gain recovered (%)", labelpad=9)
fig.text(
    0.024,
    0.926,
    "Gradient capture missed the predictive threshold",
    weight="bold",
    fontsize=17,
    color="#193348",
)
fig.text(
    0.024,
    0.855,
    "Pooled Spearman ρ = 0.459    /    Required 0.800    /    576 post-shift episodes per basis",
    fontsize=11,
    color="#364f61",
)
fig.text(0.5, 0.135, "Pre-fit gradient capture κ (log scale)", ha="center", fontsize=11)
fig.text(
    0.024,
    0.04,
    "Development only. One point per episode. The same six people recur across 24 streams. Values below 0 indicate increased loss.",
    fontsize=10,
    color="#4b6072",
)
fig.savefig("capture.png", dpi=120)
