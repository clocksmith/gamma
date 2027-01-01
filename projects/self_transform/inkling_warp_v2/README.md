# Frozen Inkling 2 Mini edits improved byte-range formatting on fresh records

## Abstract

Can one pretrained language model choose or compose compact edits to its own
weights at inference time, improve on the task at hand, and then restore its
starting weights bit for bit? We test steps toward reversible self-adaptation.
Selecting an existing edit and constructing a new one are distinct tests.
Learning to improve the editing strategy is a separate question.

We test two parts of that goal separately. Externally selected FP16 edits
raised exact answers from 9/48 to 30/48 on fresh records under the same
byte-range instruction. The trained LoRA reference scored 25/48 with an
unmatched training budget. Nineteen of 21 corrections were formatting fixes.
That run restored saved FP16 buffers. In a separate test, 505- and 479-byte
programs reversed overlapping edits exactly on quantized integer weights,
with about 27 seconds per standalone undo and no measured memory advantage.
We have not shown the quality gain and exact inversion in the same
implementation, or demonstrated model-led selection or composition.

## Terms and prior work

- **Reversible specialization:** an external procedure applies a task-specific
  edit that can be undone. We observed specialization on one task family and
  exact inversion on quantized weights in separate tests.
- **Self-adaptation:** the model itself chooses a weight program for the task.
  Selecting an existing program, composing programs, and constructing a new
  one should be scored separately.
- **Self-modification:** in the
  [matched-state optimizer paper](../../../docs/papers/self-transform-matched-state/README.md),
  the rule updates the model and the proposer updates the rule; in the
  self-modifying arm the rule helps update itself. That paper tests whether
  this helps beyond matched continued training.

[Transformer-Squared](https://arxiv.org/abs/2501.06252) selects and mixes
trained changes to the singular components of model weights at inference time.
[LoraHub](https://arxiv.org/abs/2307.13269) composes existing LoRA adapters
for unseen tasks from a few examples. Neither runtime specialization nor
composition is our novelty claim. The question is whether tiny weight
programs with exact undo deliver a better quality-cost tradeoff.

## The next test

The proposed difference from Transformer-Squared is no task-specific
gradient training, a complete per-specialist program of at most 512 bytes,
and exact restoration of the starting weight representation. That is a
joint target, not an achieved result. Constructing a program from examples
can still be task-specific fitting; count that work and any shared state.
The 505- and 479-byte packets so far restored the integer representation,
not the original FP16 checkpoint.

Under the [Deco novelty ladder](https://github.com/clocksmith/ouroboros/blob/main/docs/plans/portfolio-milestones.md#novelty-ladder),
Rung 3 requires a distinct method that improves an important tradeoff against
the strongest relevant baseline under matched constraints. Who selects the
edit identifies the method, not the rung. Rung 3 remains open: four-shot
prompting scored 16/16 versus 12/16 for the edit in the separate prompt
diagnostic, and the LoRA training budgets were not matched. Rung 4 requires
a new capability under comparable constraints or a principle shown to hold
beyond this case.

Test one reversible implementation on distinct held-out skills. Compare
model-led selection with fixed routing, cached few-shot prompting, and
resident adapters under matched examples and explicit resource limits.
Measure quality and retention alongside construction, resident memory,
context and cache costs, switching, and undo. Verify the restored weight
bytes. Report selection of existing edits separately from construction and
composition. A win does not require a selector that learns to improve itself.

## Results

Two frozen trajectory edits passed the [original decision rule](../inkling_warp_v1/confirm_gate.doc.jsonl)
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

[Protocol](PROTOCOL.doc.jsonl) · [Freeze](FREEZE.sha256) · [Scores and paired IDs](fresh/score.json) · [All predictions](fresh/predictions.jsonl)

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

The [CPU diagnostic](MATCHED.doc.jsonl) kept all twelve output contrasts fixed.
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
The [IQ02 test](INVERSE.doc.jsonl) used the 505 and 479 byte packets on actual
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
  956,264 KiB. This includes other allocations and cannot isolate device memory. This prototype
  shows reproducible inversion on a fixed lattice. It offers no measured
  memory or switching advantage over resident LoRA.

[Recomputed inverse summary](inverse-summary.json) · [Packets](packets.json)

## What changed when we rewrote the request?

[Paired diagnostic](DIAG.doc.jsonl) · [Full responses](diagnose.jsonl) · [Checks](diagnose-summary.json)

Four underlying records with a single tensor size were each presented four
ways. Compare columns within rows. Every cell has just four answers. The
strict IT01 packet, original LoRA and demonstrations stayed fixed.

| System and input | Base | LoRA | Trajectory | Four examples |
|---|---:|---:|---:|---:|
| Original, JSON | 0 | 2 | 4 | 4 |
| Original, prose | 0 | 0 | 3 | 4 |
| Rewritten, JSON | 0 | 0 | 4 | 4 |
| Rewritten, prose | 0 | 0 | 1 | 4 |
| Exact answers out of 16 | 0 | 2 | 12 | 16 |
| Total prompt tokens | 1,808 | 1,808 | 1,808 | 7,536 |
| Total generation seconds | 79.24 | 86.51 | 71.30 | 212.13 |

The system rewrite alone did not eliminate the edit's wins here. The
combined change was hardest. Raw base output contained both endpoints in
14/16 cases yet never satisfied the JSON contract. The edit scored 7/8
on offsets without the selected decimal boundary and 5/8 with it. Different
digits could explain the difference. The new probes cannot identify a
single cause of the older 0/24 result. Four demonstrations were strongest
on this small diagnostic. They were passed every time without prefix
caching. Generation times include prefill and exclude setup, fitting and
reconstruction. They cannot establish an end-to-end speed advantage.

### Why did the quote appear?

On the previously observed division prompt, the base generated `36\n`
and the strict edit appended a quote. Given that exact prefix, the
quote-minus-end-message logit gap was −7.78 for base, −6.40 for LoRA
and +2.74 for the edit. Dropping only the closing terms at the original
multipliers reversed it to −2.97 and restored the original answer.
The affected token followed the newline. The closing contrasts used
competitor 14 (slash) or 68723 (two quotes). The actual newline ID is
198. This intervention implicates the closing terms in one error without
establishing a general mechanism of retention loss.

### Removing the closing terms worked better than projection here

The [protection experiment](PROTECT.doc.jsonl) compared the two interventions
directly on 52 generations. All arms kept the same seven of eight correct
archived arithmetic controls. These are separate from the eight new
controls above. Both interventions removed the extra quote on the known
failure. **Dropping the closing terms preserved 4/4 exact ranges.**
Projection preserved 3/4. It produced a correctly quoted but incorrect end
of 37782767 instead of 37812767 on record 1100. The projected gap was −7.70.

The projection used eight reference passes, 511 bytes of extra reference
text and a temporary FP64 basis of rank 161 per layer (7,913,472 bytes
total). Identical support text and packet size do not make these
dependencies free. The smaller intervention passed the development rule
on seen cases. It has no independent confirmation.

[Protection scores](protection-summary.json) · [Raw responses](protect.jsonl)

## Decision

Prefer four demonstrations when the extra context fits this diagnostic.
The simpler edit without closing terms is the candidate to test where
prompt tokens are constrained. To establish an advantage, compare both
on multiple unseen contracts against cached examples and matched adapter
search, including the full cost of setup, switching and unrelated errors.
The current work neither establishes that advantage nor justifies a
self-improvement experiment.

[Reproduce locally](REPLAY.doc.jsonl) with `bash verify.sh`. The verified
Self-Transform v1 paper is unchanged.
