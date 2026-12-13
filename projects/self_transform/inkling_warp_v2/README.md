# Inkling 2 Mini learned the output format on new records under the same instruction

Two frozen trajectory edits passed the [original decision rule](../inkling_warp_v1/confirm_gate.md)
on fresh, separately authored records. Their combined exact count rose from
9/48 for unedited Inkling to 30/48. The reference LoRAs scored 25/48.
Both samples ask for the same kind of byte range. The [earlier changed-prompt
test](../inkling_warp_v1/fresh/score.json) still stands at zero exact answers
for every arm, including LoRA. No refitting took place here.

| New sample | Base | Trained LoRA | Frozen edit | Fixed / lost vs base | Holm p vs base |
|---|---:|---:|---:|---:|---:|
| Strict string | 3/24 | 13/24 | 15/24 | 12 / 0 | 0.000488 |
| Tensor range | 6/24 | 12/24 | 15/24 | 9 / 0 | 0.001953 |

**What changed.** In [19 of the 21 corrections](paired.json), both endpoints
already appeared in order. For example, on strict record 01 the model
changed `{"start":20285888,"end":20580799}` to `"bytes=20285888-20580799"`.
On strict record 04 every arm gave the wrong end, 17069615 instead of
17079615. The edit improved ordered endpoint hits only from 14 to 15 on
each sample. All six evaluations retained the same eight arithmetic items.
These controls are small and shared. The earlier quote regression on a
different prompt remains part of the record.

**Scope.** The two edits added two and three exact answers over their
respective LoRAs without losing any. The LoRA comparison was descriptive,
with unequal training budgets. These 474 and 448 byte IT01 packets include
the support text. They need four reconstruction passes. Each expanded LoRA
is 2,218,848 bytes, but its seeded recipe takes [only 32 bytes](../inkling_warp_v1/seed_replay.py).
The primary run restored 28,311,552 bytes of saved FP16 projections.
This is scoped evidence for formatting on the specified prompts. It does
not establish a better arithmetic model, general superiority, a second
distinct skill or an improving proposer. No Rung 3 or Rung 4 claim.

[Protocol](PROTOCOL.md) · [Freeze](FREEZE.sha256) · [Scores and paired IDs](fresh/score.json) · [All predictions](fresh/predictions.jsonl)

The independent author generated two balanced synthetic samples under the
original system message and compact JSON field order. Real tensor names and
offset frequencies need not follow this generator. The independent judge
verified the ranges and arithmetic answers, then reproduced the score file
byte for byte. The live provider interrupted generation after 108 answers.
The resumed deployment preserved the first 113 log lines and skipped those
answers. All 192 completed outputs and both readback and restoration checks
verified before scoring. Jupiter used the installed checkpoint. Cloud spend
was $0.

## Does the input key matter?

The [CPU diagnostic](MATCHED.md) kept all twelve output contrasts fixed.
On four archived query records excluded from fitting, the one-layer anchor
reduced token loss from 0.24488 to 0.12195 at a support-selected step of
0.25. The best of 64 random-key controls reached 0.12999 and their median
was 0.18306. **56 of 64 random keys also improved loss.** The anchored
query slope was −2.1400 and the most negative random slope was −0.05839.
A large local slope ratio therefore overstates the final loss difference.
One small query set cannot establish a generation win. This was FP32
teacher forcing on layer 23, separate from the two-layer GPU comparison.
[Full controls](matched.jsonl) · [Summary](matched-summary.json)

The original CPU trial stopped at a norm assertion. The [restarted run](CPU.sha256)
used double-precision norm accumulation in every arm. During these checks
CPU and GPU shared a host. Timings are descriptive only.

## Can the edit undo itself?

Yes, on the row-scaled integer representation, with significant cost.
The [IQ02 test](INVERSE.md) used the 505 and 479 byte packets on actual
Inkling attention output weights in layers 22 and 23. Each packet adds
31 bytes to IT01 to bind the choices that depend on later logits.
Recomputing each layer's input from its unchanged or restored prefix
allowed integer subtraction without retaining the original matrices for
undo. The two packets changed 10,884,630 and 10,802,369 entries respectively.
The [20 writes and eight transitions](inverse.jsonl) verified every
round trip. All 19 writes from a prior interrupted attempt reproduced
their direction and matrix hashes in the completed run.

* Removing A from AB required clearing both in ascending layer order and
  replaying B in descending order. The result matched B alone. That took
  79.76 seconds. Standalone apply took 26.20–26.79 seconds and undo
  26.44–26.93 seconds, including verification. The experiment used 80
  support passes across all transitions.
* Initial quantization changed **both** FP16 buffer hashes. All four
  decoded baseline answers survived quantization and all four replayed
  exactly after reset. The active programs gave four quoted ranges,
  two with correct endpoints. These four archived checks do not transfer
  the 30/48 result to the integer representation.
* The working integer matrices took 28,311,552 host bytes plus 18,432
  bytes for scales alongside the device views. This already exceeds the
  original FP16 backup. Temporary storage includes 12,582,912 GPU bytes
  for keys, a 28,311,552 byte FP32 direction per layer, key readbacks
  and 14,155,776 byte FP16 uploads and readbacks. Peak process RSS was
  956,264 KiB, not a measure of incremental device memory. This prototype
  shows reproducible inversion on a fixed lattice. It offers no measured
  memory or switching advantage over resident LoRA.

[Recomputed inverse summary](inverse-summary.json) · [Packets](packets.json)
