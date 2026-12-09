"""Aggregate complete seed receipts and render the one results plot (stdlib only)."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import mean, stdev

ARMS = ("base", "grpo", "sft")
SEEDS = (17, 29, 43)
METRICS = ("pass1", "pass8")


def interval(x):
    center = mean(x)
    # Two-sided 95% Student t, 2 degrees of freedom.
    half = 4.3026527297 * stdev(x) / len(x) ** 0.5
    return [center, center - half, center + half]


def receipt(file, arm, seed):
    rows = [json.loads(s) for s in file.read_text().splitlines()]
    identity = rows[0]
    train = [r for r in rows if r["kind"] == "train"]
    ev = [r for r in rows if r["kind"] == "eval"]
    if (identity["arm"], identity["seed"], identity["smoke"]) != (arm, seed, False):
        raise ValueError(f"wrong identity: {file}")
    if len(train) != (0 if arm == "base" else 120):
        raise ValueError(f"missing training rows: {file}")
    if len(ev) != 164 or len({r["task"] for r in ev}) != 164 or rows[-1]["kind"] != "complete":
        raise ValueError(f"missing evaluation or completion receipt: {file}")
    return dict(
        identity=identity, tasks=[r["task"] for r in ev],
        training_tasks=[r["task"] for r in train],
        draws=sum(len(r["tokens"]) for r in train),
        updates=sum(r["optimizer_steps"] for r in train),
        seconds=rows[-1]["seconds"], training_reward=[r["reward"] for r in train],
        reward_groups=dict(Counter("mixed" if 0 < r["reward"] < 1 else
                                   "all_pass" if r["reward"] else "all_fail" for r in train)),
        train_reasons=dict(Counter(s for r in train for s in r["reasons"])),
        **{metric: dict(rate=mean(r[metric]["pass_"] for r in ev),
                        tokens=mean(t for r in ev for t in r[metric]["tokens"]),
                        kl=mean(r[metric]["kl"] for r in ev),
                        reasons=dict(Counter(s for r in ev for s in r[metric]["reasons"])))
           for metric in METRICS})


def plot(arms):
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="720" height="290" '
           'viewBox="0 0 720 290" font-family="sans-serif">', '<rect width="100%" height="100%" fill="white"/>']
    out.append('<text x="36" y="30" font-size="18">HumanEval: mean and 95% seed intervals</text>')
    def x(v): return 158 + 520 * min(1, max(0, v))
    for pct in (0, 25, 50, 75, 100):
        xx = x(pct / 100)
        out.append(f'<line x1="{xx}" x2="{xx}" y1="50" y2="242" stroke="#ddd"/>')
        out.append(f'<text x="{xx}" y="265" text-anchor="middle">{pct}%</text>')
    for i, (arm, label) in enumerate(zip(ARMS, ("Base", "GRPO", "Filtered SFT"))):
        y = 73 + i * 66
        out.append(f'<text x="36" y="{y+16}">{label}</text>')
        for j, (metric, color) in enumerate(zip(METRICS, ("#116685", "#b94b37"))):
            mid, lo, hi = arms[arm][metric]
            yy = y + j * 22
            out.append(f'<line x1="{x(lo)}" x2="{x(hi)}" y1="{yy}" y2="{yy}" stroke="{color}" stroke-width="2"/>')
            out.append(f'<circle cx="{x(mid)}" cy="{yy}" r="5" fill="{color}"/>')
    out.append('<text x="36" y="281" font-size="12"><tspan fill="#116685">Greedy pass@1</tspan>'
               '<tspan dx="20" fill="#b94b37">Sampled pass@8</tspan></text></svg>')
    return "\n".join(out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("receipts", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    raw = {arm: {seed: receipt(args.receipts / f"{arm}-{seed}.jsonl", arm, seed)
                 for seed in SEEDS} for arm in ARMS}
    runs = [row for group in raw.values() for row in group.values()]
    if len({tuple(row["tasks"]) for row in runs}) != 1:
        raise ValueError("mismatched held-out tasks")
    for k in ("protocol", "revision"):
        if len({row["identity"][k] for row in runs}) != 1:
            raise ValueError(f"mismatched {k}")
    for seed in SEEDS:
        a, b = (raw[arm][seed] for arm in ("grpo", "sft"))
        if a["draws"] != 960 or b["draws"] != 960 or a["training_tasks"] != b["training_tasks"]:
            raise ValueError(f"unmatched rollout budget at seed {seed}")
    def rates(arm, metric):
        return [raw[arm][seed][metric]["rate"] for seed in SEEDS]
    ci = {a: {m: interval(rates(a, m)) for m in METRICS} for a in ARMS}
    paired = {f"{a}_minus_{b}": {
        m: interval([left - right for left, right in zip(rates(a, m), rates(b, m))])
        for m in METRICS} for a, b in (("grpo", "sft"), ("grpo", "base"), ("sft", "base"))}
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "summary.json").write_text(json.dumps(dict(arms=ci, paired=paired, seeds=raw), indent=2) + "\n")
    (args.out / "pass-rates.svg").write_text(plot(ci) + "\n")


if __name__ == "__main__":
    main()
