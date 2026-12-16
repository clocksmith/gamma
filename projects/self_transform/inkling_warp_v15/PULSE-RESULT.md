# Opposite edits across passes do not cancel here

**The two balanced schedules moved the factual logits 1.45 and 1.42 times as far as the isolated-pass reference.** Both exceed the 0.50 stop threshold. Retire the cancellation premise for these interventions. There is no training run to follow.

[Forward-only protocol](PULSE.md) · [Results](PULSE-TABLE.md) · [Recorded responses](receipts/pulse01.jsonl)

The reference pools the first and last isolated visits. Each balanced schedule had the same total squared injection size as a single visit. The first placed equal and opposite inputs on visits one and two. The second used relative strengths 1, −2 and 1. We used both the saved query input direction and a seeded random direction. The intervention ran on the actual 48-block graph with its four feedback messages. No weight bytes were changed.

## What the final choice missed

Both balanced schedules preserved every originally correct factual **first token**. Neither changed the leading token on any coding prompt. Yet both moved the full score vector on the factual prompts at least as much, in relative terms, as on the coding prompts. The test required a factual ratio of at most 0.20 and a coding ratio of at least 0.50. A logit change measures sensitivity. It cannot establish better generation.

The three individual responses also give an exploratory check on the idea of cancellation. Predict the balanced response by adding the measured individual logit changes with the normalized signed coefficients. The [comparison](RESPONSE-TABLE.md) uses the stored inner products to measure the distance to the actual combined response. For the three-visit schedule the two factual cosines are −0.008 and −0.048. The linear prediction pointed almost perpendicular to the observed change. Across both schedules, both directions and both panels, relative error ranged from 0.93 to 1.17. This tests finite perturbations at one site and size. Infinitesimal responses could behave differently.

The zero intervention reproduced the original logits and the three-visit query perturbation reproduced its own logit hashes on repeat. The full checkpoint and original factual logits matched after each direction was removed. Total worker time was 873.6 seconds, with peak RSS 21,216,308 KiB. The coding inputs were ordinary development prompts. No sealed input or new example was used.

Recount with `python3 -B pulse_report.py` and `python3 -B pulse_residual.py`.
