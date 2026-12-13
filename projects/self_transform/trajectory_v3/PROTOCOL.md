# Multi-position weight programs, CPU development gate

Keep the prior [AL02 run](../anchor_lifting_v2/README.md) unchanged. The
previous generation result was scored on all prompts. It failed the base and
positive-control criteria. The previous SVD arm was a reset low-rank fit of
the same map, without gradient training. Holm correction was demanding but
possible. Nine wins and zero losses give 1/512, below the .0025 first cutoff.

An independent author prepared disjoint calibration and sealed cases. A
separate scorer wrote [the decision rule](score.py). Use the Qwen3.5-0.8B
weights and CPU code pinned in [the earlier replay](../anchor_lifting_v2/REPLAY.md).
The provided closed-thinking template and greedy unrestricted generation run
until EOS or 16 tokens. Score the entire trimmed response. Use a strict range
protocol, JSON binding and unrelated retention. Freeze hashes before reading
development cases. No access to sealed cases unless development passes.

Four demonstrations per primary skill. Use the entry, highest-loss internal
structural token and end-of-turn prediction positions. A packet holds each
token sequence once, three position/target/competitor records, a shared
token dictionary, site convention, mode and signed scale. Count compressed
bytes including framing, model fingerprint and checksum. Fit both last MLP
down projections at 0 and ±{.01,.025,.05,.10,.20} in joint Frobenius norm.
Drop the last anchor if over 512 bytes, requiring at least three. All four
supports enter every score. Cache only through the input of layer 22's down
projection. Every scale recomputes layer 23 because its input changes. Require
identical reconstructed matrix hashes and exact inverse on both Q16 matrices.

The two compact controls use the same support and scale budget with 48
coordinates total or fixed pseudorandom directions. ICL supplies all four
examples at inference. Reset LoRA trains both factors of a fresh rank-four
adapter at layer 23 for ten Adam steps at .002 on all support target tokens
including termination. Select the lowest of eleven losses. It uses 73,728
FP32 factor bytes and gradient computation. Report this as a reference with
more storage and different compute. No gradient passes for compact arms.

Require 14/16 base retention, 10–80% base on both skills, at least two net
additional correct for both LoRA and ICL on each, and at least one for anchors
with no retention breaks. Otherwise close development without releasing
sealed cases. Only after a pass, test on 32 independent instances per skill
with the frozen scoring rule and Holm family. A later evolving-proposer
comparison requires useful specialization first. No promotion by proxy.
