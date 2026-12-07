# Can the matched audit detect a genuine rule improvement?

On a single frozen panel of 24 quadratics, substituting a supplied curvature-aware update for a gradient step reduced the median one-step loss by **90.56% with history reset and 95.45% with history retained**. All 24 rule comparisons favored the substitution within each history policy. In the history-only control, the two rule labels use identical updates. Retaining history improved the median loss by **25.24%**, while each of the 48 within-policy rule comparisons was exactly tied. Every per-case gate passed. These planted effects calibrate the attribution procedure for large smooth effects. The study does not measure sensitivity to small learned improvements or demonstrate a self-improving optimizer.

Three separate agents built the rule, authored the held-out cases and scored the results. The builder had no case or score access. The scorer fixed its statistics and the prefix budget/identity checks before the cases were delivered. The independent holdout freeze was `5e4d6b49b89013c479caa355d39dbb4b3138fed3`, its release was `65344a0ac8ba8b950b7575608f2d902463a009bf`. The builder froze at `916f8e9f7ce6aed41fcf21d188d77267bbfbeccf`, the finalized scorer at `0e8b86729`, and the panel entered Gamma at `991ef7aff` before the one execution. The analysis units are the sampled objectives. Reported intervals are marginal order-statistic intervals; the two directional rule tests use Holm adjustment. Separate arithmetic checked all 192 cell losses and all 48 parent losses. No model calls or paid inputs were used.

With Python 3, replay from this directory into an empty temporary directory. The recorded receipts contain no elapsed times. All files needed for both steps are included.

```sh
out=$(mktemp -d)
python3 -I control.py holdout/cases.json "$out/measured.json"
python3 -I score_controls.py holdout/cases.json 401b0d7d5ff451d1a3b8216d4f258c3fed47e5bd8516fabf61900ec17b1ec379 "$out/measured.json" > "$out/scored.json"
cmp measured.json "$out/measured.json"
cmp scored.json "$out/scored.json"
```
