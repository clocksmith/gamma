# Can an edit change the next decision before the answer is supplied?

**Stage 1 frozen CPU reference. Stage 2 awaiting an owner GPU window.**
No GPU reservation, model inference, task generation, holdout access or spend.
This freeze covers the intervention, packet format, diagnostic and stop rules.
The runtime binding, independent cases, scorer and schedule still need an
execution manifest. Nothing here authorizes a launch.

## Evidence boundary

- [Forward-only v1](../forward_only_v1/README.md) at `e18248901d` tested a
  particular allocation of 16 scalar calls. Evolution split 12–12 with the frozen
  basis and lost 17/24 streams to fixed Walsh. It tried three radii and spent six
  calls updating directions. Both fixed arms tried nine radii. Scalar feedback
  remains an open alternative. Here B3 and C have identical search schedules.
- [Inkling CPU v1](../inkling_cpu_v1/README.md) at `30ec39a544` cached final
  features for two Yes/No head rows. Support cost 147.98 s for 64 numerals
  with both prompts. Parity tied fixed search on validation. Internal edits
  require fresh downstream computation. No timing projection from cached heads.
- [November v5](../../reconfiguration/query_swiglu_fastweight_v5/README.md)
  at `6f684ee52` scored 739/768 against 700 with a cached table and 747
  for the plain activation classifier. These were development classifications.
  [Associative delta](../../reconfiguration/associative_delta_v1/README.md)
  assumes a desired local value. Neither study supplies that value for generation.
- [Reploid](https://github.com/clocksmith/reploid/blob/102d142224e1a408b751e69cabc39f1db150cb8a/docs/evidence/inkling-adapter-studies/README.md)
  reported 2→18 and 4→15 correct out of 24 on two range tasks. Its trainer
  used training and validation splits, ten scales and rank-one factors on
  120 projections. The strict export was 2,218,848 bytes. Its original
  twelve-pass preflight alone exceeds eight. Treat a capped refit as a new
  comparator and require it to qualify independently.

## One proposed bridge from an answer to an edit

A causal model sees identical information at identical prefixes. Later hidden
states contain supplied tokens. We never subtract two continuations or feed
the token being predicted. Fix physical layer 23, final application, the
2,304 × 3,072 attention output matrix after gating and before the convolution.
This one site matches the output row width and avoids recurrent reuse.
The convolution, residual paths, state mixing and normalization can redirect
or erase the signal. The following direction is a falsifiable proxy.

Four disjoint labeled supports per episode. Before inference the task author
marks one canonical decision token in each answer (first required delimiter
for format, first result digit for arithmetic, using the pinned tokenizer).
Freeze the exact preceding tokens, including any earlier canonical answer
tokens. Report how much prefix was supplied. A callback sees **only** that
prefix and current weights. Actual query generation always starts at the
prompt and receives zero answer tokens.

1. On supports 1–3 capture the input key to this projection at the last
   prefix position and the next-token logits. Normalize each key to unit
   length to form X. Let t be the required token and b the current argmax.
   Use the frozen output row difference head[t] − head[b]. Divide it by
   the fixed projection row scales, normalize it, then multiply by
   8√(2304 × 3072) to form a row of Y. Already correct rows get zero.
   This posits an identity map from local output to final hidden state.
   It is neither a measured Jacobian nor an inferred correct activation.
2. Fit D = Yᵀ(XXᵀ + 0.1 I)⁻¹X in lattice units. Bound each entry by 2,048
   via uniform shrink using the factor bound in [ridge.py](ridge.py).
   Compile once before support 4. No sign, position or scale selection there.
3. On **one identical fourth prefix** measure base, floating D, nearest-even
   integer D, decoded packet, then its opposite. All start from Q0 and
   fresh state. These five calls plus three fit calls exhaust the eight
   passes. Record top token, correctness, target margin over the best other
   token, and every fix and break. A better margin alone earns no correction.
   Never choose the opposite retrospectively. Return to Q0 on exceptions.
4. The floating contrast diagnoses delivery of the proposed direction.
   The next contrast isolates rounding. The packet contrast measures the
   extra loss from encoding. The reversed sign tests directionality.
   Passing these diagnostics still leaves autonomous generation unproven.

## Undo and storage contract

Convert this matrix once. Each positive row peak divided by 16,384 gives an
FP32 scale (zero rows use 1). Round normalized values to nearest-even int16.
Hash the fixed site, dimensions, scales and Q bytes. This SHA-256 covers the
edited lattice. Verify the unmodified checkpoint separately. Q0 restoration
does not invert the original conversion from BF16.

Zero-pad D to powers of two. Compute two-sided Walsh coefficients divided by
the padded area and take the 72 largest absolute values, ties by row then
column. Frozen-slot arms refit just their specified coefficients. Multiply by
256, shrink uniformly to fit ±32767 and an absolute sum ≤ 524288 with 36 units
of rounding headroom. Round to nearest-even and omit zeros. The decoder sums
signed Walsh outer products in int32 and divides by 256, rounding half away
from zero **once per packet**. Apply or subtract that same integer matrix in
tiles. No wraparound, clipping, activation cache or mutable basis at decode.
At most two active distinct packets give |Q| ≤ 16384 + 2 × 2048.

| Bytes per skill | Contents |
|---:|---|
| 42 | Format and site, layer, count, dimensions, Q0 digest |
| ≤432 | Up to 72 pairs of uint16 Walsh indices and int16 strengths |
| 32 | SHA-256 of header and records |
| **≤506** | All skill-specific apply and undo data, little endian |

The common decoder and preexisting Q0 are required. Count the 9,216 scale
bytes, two 32-byte live digests, packet membership, fitting and decode scratch,
capture tensors, model copies and any backend repacking separately. The dense
FP64 Walsh score matrix alone occupies 128 MiB at full shape. The reference
materializes dense diagnostics. There is no total-memory or speed claim.
Proposer slots occupy up to 288 payload bytes per arm plus container overhead.
Require a fresh-process decode with only Q0, decoder and packet. Compare A,
B, AB, BA, AB−A against B, BA−B against A, both final hashes and clean-state
generation after each removal. Score both skills while stacked. An unchanged
hash after rollback alone says nothing about stacked accuracy.

## Stage 2 gates, in order

One owner-specified overnight Jupiter window ending before Monday use.
Use the local Inkling 2 Mini text manifest
`ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17`.
Require all 282 shards, runtime and tokenizer hashes, exact site/shape,
causal prefix parity, deterministic reset, CPU/GPU packet agreement,
full run time and memory projection with teardown reserve, and an idle host.
No competing service eviction, downloads, cloud spend or automatic extension.
Abort on contention, insufficient time, changed inputs or replay drift.
No partial run qualifies. Pin runner, independent scorer, disjoint task
families, support order, queries and caps before access. A failed gate ends
this version. Any replacement needs a new protocol and fresh cases.

**Development.** Two skills, strict emission contracts and multi-step byte
arithmetic. Use 48 independently authored four-support episodes per skill
and one fresh generation per episode plus separate unrelated controls.
Reject floor or ceiling (Q0 generation outside 10–65%), any original-model
versus Q0 decision mismatch on development, or a capped reset adapter
gaining under 10 percentage points on either skill. Require room beyond ICL
(at least 10 errors per skill). On the fourth prefixes require positive net
fixes for float and integer D. Require the packet to recover ≥50% of the
floating net fixes, gain ≥5 net decisions over Q0 and beat the opposite by
≥5 decisions per skill. Report per-item overlap. Require ≥5 net fresh
generation fixes per skill over Q0 with no unrelated breaks on 48 controls per skill.
Stop here on failure. No proposer comparison without useful programs.

**Matched comparisons.** At most eight single-example adaptation forwards
per arm per episode, 512 input tokens per pass, same four examples, no query
feedback, gradients or free capture passes. Log all token counts, actual
calls, fitting, transfers, peak bytes, apply and undo time, prefill and
decode. Give all arms the same wall and compute ceilings fixed from runtime
qualification. No padding away efficiency differences. Score greedy output
through EOS or 64 tokens, invalid or unfinished answers wrong. Exact parse
and value required. Keep format failures separate from arithmetic errors.

- Untouched original and Q0, plus Q0 with exactly the four demonstrations in
  context. Count their prompt cost. Require context fit without truncation.
- Fixed coordinate/head search, fixed Walsh slots, and episode-reset
  ten-scale rank-one attention adapter. Pin their exact search menus and
  seeds before development. Give each all eight calls. Include a direct
  activation readout on the marked-token diagnostic and an output-row
  correction on generation. No classifier gets credit for full answers.
- Test the current-support packet against all of these. For the later
  proposer comparison B3 and C inherit identical slots from the last of
  four emission episodes. On four shifted arithmetic episodes both refit
  strengths on the same three supports every time. After rewind both
  compute the current top slots. B3 discards them, C adopts them for the
  **next** episode only. First shifted packets must match. This tests a
  one-episode memory rule. Include the history-free current-support packet
  as a strong control. No decision or score from the fourth prefix or
  queries may enter the update.

**Confirmation only after development.** Require a separate sealed manifest
with 48 independent paired streams, disjoint templates and operands, at
least 48 fresh generations per skill and 100 unrelated controls. Score
per-stream exact accuracy differences (candidate minus comparator). Report ties, fixes, regressions,
first shifted decisions and later episodes separately. Use one-sided exact
paired sign tests excluding ties, Holm family alpha 0.025 over all primary
skill × comparator contrasts per gate. Require ≥10 percentage points mean
lift on each skill against each generation control, <2% previously correct
controls broken (denominator = Q0-correct controls), and both stacked skills still above Q0 with exact unload.
Only this supports a scoped Rung 3 candidate. For evolving C also require
≥3 points over B3, reset, fixed Walsh and history-free packets on all
post-shift episodes averaged together, identical time and compute ceilings, exact base recovery and no retention breaks after reset. Require
replication across independent models and shifts before any Rung 4 claim.
No existing evidence meets these gates.

## Offline verification

Run here with Python 3.13 and NumPy 2.2.3. No model or network required.

```sh
shasum -a 256 -c FREEZE.sha256
python3 -B -m unittest -v
```

[CPU receipt](qualification.json) records constructed sign and compression
counterexamples and overlapping full-shape synthetic packets. Its examples
test logic only. The real model's response and the feasibility of the
eight-pass reset comparator remain unknown.
