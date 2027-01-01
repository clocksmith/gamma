# Self-edit v1: does a model's choice of weight edit beat a fixed search?

**Current Lane 2 research:** [Inkling 2 Mini recurrent Self-Edit](inkling_2_mini/README.md).
This page preserves the earlier study record.

Status: **Stage 1 audit and Stage 2 mechanical checks complete, 2026-12-10.**
The [Stage 2 receipt](stage2/README.md) records checkpoint identity, state reset
and fresh-process reload. The paired math replication and the matched-budget
edit-selection study are pending. The latter still needs a protocol freeze.
This file holds the goal, the plan and the audit of the paper we are answering. It follows the
[experiment standard](../../distillation/wgsl/EXPERIMENT-PROTOCOL.doc.jsonl) and sits at
[roadmap](../../distillation/wgsl/RECONFIGURATION-ROADMAP.doc.jsonl) rung 6, with one
difference the roadmap calls out as a separate intervention: the base weights change.

## Goal

Fan et al., "Language Models Can Rewrite Their Own Weights"
([arXiv:2611.21885v2](https://arxiv.org/html/2611.21885v2)), report that
Qwen3.5-27B chose a persistent weight edit that scored 6.6 points higher on 490
held-out math problems. They do not compare that choice with a fixed search.

**Question.** Given the same eligible tensors, edit families, practice examples,
activation access, feedback and total budget, does the model pick a better
persistent edit than a fixed-script search and a deterministic activation-derived
rule?

**What would count.** A patched checkpoint that reloads in a fresh process with no
special prompt and no added per-answer computation, and beats the strongest
eligible control by a margin frozen in advance, on unseen math and without a
regression beyond a frozen limit on one unrelated capability.

**What would refute it.** The model-chosen edit ties or loses to the fixed search,
or its gain is only capped answers finishing and vanishes at a larger token cap or
against a concise-answer prompt. Either result is reported as it stands.

## What the paper shows (read 2026-12-10)

Read from the HTML. Tables 4 to 6 and Appendix C came through only in summary and
need a second read before they are cited.

| Fact | Where |
| --- | --- |
| 27B base 57.2%, edited 63.8%, +6.6 [5.0, 8.1], 490 problems, 8 answers each, same seeds | Tab. 13, App. E.9 |
| The edit: time-step bias +0.5 in all 48 linear-attention layers. Tensor names are not given | Sec. 3.6, Tab. 13 |
| Cap 16,384 new tokens on the 490-problem test; the session's own tests used 4,096 | App. D.3, E.9 |
| Answers that ran out of tokens: base 33.6%, edited 26.1% | App. E.9 |
| Answer-level pairs: 439 right only with the edit, 182 right only without | App. E.9 |
| It is the best of eight second-protocol sessions (seeds 0 to 7). Three submitted, five withdrew. The others that were scored: +0.5 (not significant) and +4.0 | Tab. 13 |
| Two sessions under an earlier version of the protocol, and three stopped sessions, are not counted | App. E.9, D.3 |
| The first protocol's edit gained +1.1 (p 0.038) | Tab. 8 |
| Every session starts from the base weights. No edit is stacked on another, and no edited model edits itself | Fig. 1, App. E.9, App. A |
| No random-edit, fixed-sweep, concise-prompt, larger-cap or regression control was found | whole paper |
| No code, checkpoint, patch or per-problem output was found. No checkpoint revision is stated | whole paper |

**The published counts leave the source of the 257 net gains undetermined.**
Treating correct, completed wrong and capped as disjoint outcomes, exact tables
with identical overall accuracy, cap counts and paired gains and losses allow
both of these explanations for session 8:

- All 257 net gains cross the cap boundary, and completed pairs contribute zero.
- All 257 net gains come from pairs where both answers complete, and cap
  crossings contribute zero net correctness.

The sharp range of net gains among completed pairs is `−182 to +360` for
session 8 and `−246 to +360` for session 2. These are feasible counts under the
reported margins, using nearest-tenth rounding, and are not confidence
intervals. The paper does provide part of the paired breakdown for its earlier,
different edit. For that edit, 41 of the 42 net correct answers crossed the cap
boundary. [Appendix E.9](https://arxiv.org/html/2611.21885v2#A5.SS9),
[Appendix E.4](https://arxiv.org/html/2611.21885v2#A5.SS4).

The [audit script](stage2/audit_published_margins.py) generates both witness
tables. If `G` is the number of new correct answers, the number of completed
wrong answers that turn correct is at least `max(0, G - base capped)` and at
most `min(G, base completed wrong)`. Apply the same calculation in reverse to
the lost correct answers. The two independent ranges give the bounds on their
difference. After allocating these transitions and correct-to-correct pairs,
the remaining wrong/capped rows and columns can always be filled in as a
nonnegative 2×2 table with equal remaining totals. A fresh replication can
report the actual pair table at each cap and compare against the finishing
controls.

## What we already have

Verified in this repository:

- **Channel gain** (rule ours, applied at inference, base checkpoint untouched).
  9B: base and every gain or control arm 0/16, trained adapter 11/16; every
  non-adapter output failed the shader interface before compilation, so numerical
  accuracy was never measured. 27B cross-domain replay: all four conditions 4/6.
  [9B](../../distillation/wgsl/channel_gain/CONFIRMATION-RESULTS-04.doc.jsonl),
  [27B](../cross_domain_screen/REPLAY-RESULTS-01.doc.jsonl).
- **SwiGLU fast weights** (closed-form low-rank update, no gradient steps). On
  development tables the update with the table removed scored 739/768, the base
  with the table 700/768, and a plain readout 747/768. One model, development
  only, not sealed. The simpler readout won.
  [v5](../query_swiglu_fastweight_v5/README.md).

- **Self-Transform matched-state receipts** (verified 2026-12-10; apparent
  self-improvement vanished against equal-budget fixed rules):
  - `writer_digits_matched` (commit `5f5054eb3`, private holdout freeze `f2ef6fb`,
    [README](../../self_transform/writer_digits_matched/README.md#L3),
    [scores](../../self_transform/writer_digits_matched/results/independent-score.json)):
    48 paired seeds on writer-disjoint UCI `optdigits.tes`. Naive continuation
    (`static_parent -> evolving_retain`) cut median NLL by `+25.97%`
    (`[+25.53%, +27.08%]`, 48/48 wins). At matched state and equal budget
    (`fixed -> evolving`), the gain dropped to `+0.35%` (`[-0.62%, +1.29%]`,
    28/48, Holm `p = 0.312`) with reset history and `-1.19%`
    (`[-2.10%, -0.43%]`) with retained history; both upper bounds exclude a
    `+2%` gain, and tuned Adam beat `evolving_retain` 48/48 (`-11.09%`,
    `[-13.12%, -9.05%]`).
  - `writer_digits_three_arm` (commits `ae448c5ad`, `ea9aa18bc`,
    [README](../../self_transform/writer_digits_three_arm/README.md#L5-L11),
    [scores](../../self_transform/writer_digits_three_arm/results/independent-score.json)):
    3x2 decomposition (`identity`, `frozen_learned`, `evolving` x `reset`,
    `retain`) on 48 fresh seeds. Naive continuation `+25.98%` (48/48); ongoing
    evolution vs frozen learned `-0.05%` (`[-0.38%, +0.56%]`, Holm `p = 1.000`)
    reset and `-0.22%` (`[-0.82%, +0.30%]`, Holm `p = 1.000`) retain; all six
    matched contrasts fell strictly inside `[-2%, +2%]`; tuned Adam (`-10.77%`)
    and tuned SGD (`-5.46%`) both won 48/48.
  - `audit_sensitivity_controls_v1` (commits `916f8e9f7`, `0e8b86729`,
    `991ef7aff`, `830c759e4`,
    [README](../../self_transform/audit_sensitivity_controls_v1/README.md#L3-L5),
    [scores](../../self_transform/audit_sensitivity_controls_v1/scored.json)):
    24 frozen quadratics. Planted curvature-aware rule reduced median loss
    `90.56%` (reset) and `95.45%` (retain, 24/24 each); history-only control
    reduced loss `25.24%` (24/24) while all 48 within-policy rule comparisons
    tied (`0.0`), calibrating that the matched audit detects real rule gains
    without fabricating them from carried state.
  - `fork4_planted_controls_v1` (commits `5cc6a13ff`, `4abb6c235`, `1a5c68c01`,
    `c114b4515`, `c1b85a5b1`,
    [README](../../self_transform/fork4_planted_controls_v1/README.md)):
    `digits` (4,800 units), `huber` (2,400), and `mlp` (2,400). Naive
    `before_after` and iteration-matched `ablation_iter` inflated spurious
    extra-compute controls (`+0.48` to `+0.70` and `+0.05` to `+0.39`), while
    `fork4` kept null/spurious medians near `0`. The frozen promotion rule
    passed in `digits` and `huber`. On the smallest MLP planted effect
    (+2.54%), fork4 detected 0.5% of cases against 4.2% for the
    compute-matched rerun. The shortfall of 3.7 percentage points exceeded
    the frozen two-standard-error limit of 2.8 points. The shared-stream
    compute-matched rerun also led on that effect (4.6%) and on mean detection
    across the four digits effects (45.3% versus 42.9%) in the secondary
    comparisons. The score replay matched the archived JSON byte for byte
    (SHA-256 `d4822b5c4632ea2a798a7c984c292298811ae40b343e2a18110bacdbf9fc0ec5`).
    The frozen method missed Rung 3, so the dependent Rung 4 external
    replication was gated off.
  - `self_transform_transfer_audit_v1` (development only, nothing sealed;
    [README](../../self_transform/self_transform_transfer_audit_v1/README.md#L11-L14),
    [lab record](../../self_transform/self_transform_transfer_audit_v1/lab/RECORD.doc.jsonl#L55-L79)):
    exploratory `10/12 vs 7/12` probe did not reproduce; retrospective
    development groups had `0` positive transfers (44 none / 8 harm within
    cycle; 3 none / 3 harm next cycle); in step 3 lab (24 check lineages), the
    adaptive audit missed qualification against reset-only on planted transfers
    (`0.422` vs `0.532`, `-0.110` BA, CI `[-0.272, -0.042]`), and real lineages
    yielded only 1 genuine transfer in 24 (claim gate required >=5).

## Doppler gap (verified against Doppler `5c897c1e8`, 2026-12-10)

| Surface | Verified in Doppler `5c897c1e8` | Stage 2 implication |
| --- | --- | --- |
| Public entrypoint (`src/index.js`) | Exports `DOPPLER_VERSION`, `GENERATION_CONTRACT`, `GenerationError`, `resolveGenerationOptions`, `validateGenerationInput`, `doppler` (`dr`), `generate`, `load`, `open`, `openCapsule`, `createDopplerProvider`, `createCapsuleStreamAccumulator`, `capsuleOperationSnapshots`. No `createSession()` or `{ Rig, Run }`. | `smoke_draft/stage1_doppler_bridge.mjs` fails at startup; any Doppler bridge must target `doppler`/`openCapsule` or a new session export. |
| Qwen3.5 conversion configs (`src/config/conversion/qwen3/`) | Present for Qwen3.5 at `0.8B`, `2B`, `9B`, and for `27B` at Qwen3.6 / Qwen3.8 only. **None for Qwen3.5-27B.** | Patched HF shards cannot be converted into a Doppler Capsule until a Qwen3.5-27B config is added and reference-checked. |
| Scoring / logits contract (`src/inference/target-sequence-scoring.js`, `src/client/model-host/model-session.js`) | `scoreTargetSequence` accepts text and returns per-token log probabilities for up to 32 target tokens with thinking disabled. The advanced model session exposes `prefillWithLogits` and `decodeStepLogits` when raw access is available. | Use the advanced methods for a forced-token replay after converting the checkpoint. The Doppler route still needs conversion and numerical parity on Qwen3.5-27B. |

## Stages

Each stage ends with a written result. A later stage starts only after the one
before it, and anything billable only after the owner approves it.

1. **Source audit, zero GPU.** Finish the second read of the paper; look for
   released artifacts; audit our own receipts with exact commits, files and lines:
   what ran, what failed before evaluation, what never reached sealed confirmation.
2. **Compatibility smoke (PyTorch-first adopted).** Answer the research
   question first on the checkpoint we can pin using `--backend pytorch` in
   [stage2/stage2_smoke_harness.py](stage2/README.md):
   (a) verify tensor names, `F32` `dt_bias` dtypes, exact single-pass patch
   diff, state reset (Check 3), and sequential fresh-process reload (Check 4);
   (b) run the **noise pilot** (unchanged-vs-unchanged variance across fresh
   seeds; the paper samples at temperature 0.6 with thinking on and says reruns
   diverge, so the margin and seed counts come from that measured spread);
   (c) run a small paired base-vs-patched comparison separating `CORRECT`,
   `COMPLETED_WRONG`, `CAPPED`, and `INCOMPLETE_NO_EOS` under the
   **scorable-output gate** (every arm's output reaches the scorer, non-EOS
   early stops are graded `INCOMPLETE_NO_EOS` rather than finished, and
   unscorable outputs are counted apart from wrong ones). Stop if the baseline
   does not match. **Claim boundary:** a successful PyTorch run supports the
   research result **only** and does **not** qualify Doppler; Qwen3.5-27B
   conversion and Doppler's full-logits scorer interface remain hard gates for
   Doppler claims (`--backend doppler`), not prerequisites for the PyTorch
   reference. The unrun [draft harness](smoke_draft/README.md) stays untouched
   for provenance; live execution remains gated on owner approval for model
   download and compute.
3. **Hindsight control.** A fixed sweep around the published bias. This tests
   whether choosing adds anything once the knob is known. It is not discovery.
4. **Discovery track, frozen first.** Neither the model nor the search starts with
   the winning location marked. Arms:
   - unchanged weights;
   - unchanged weights with a frozen concise-answer prompt;
   - fixed or random search at equal budget, with its script and trace kept;
   - a deterministic activation-derived edit;
   - model-chosen edit;
   - **placebo edit** (adopted control): same tensors and size as the candidate,
     with sign or layer assignment randomized. It separates "this direction
     helps" from "any nudge of that size shortens answers". A random search is a
     search arm, not this;
   - **finishing controls** (adopted control) that leave the weights alone:
     thinking off or a thinking budget, and a stop bias at decoding. If one
     matches the edit, the result is a serving setting;
   - **trained comparator** (explicitly gated on owner compute approval): the
     same bias terms tuned by gradient on the same practice examples at the same
     budget. Do not launch without explicit owner approval for training compute.

   Every arm records which model diagnoses and proposes. In the paper the edited
   model is its own editor; a stronger outside model as editor is a separate arm
   and a different claim.

   Diagnosis, activation reads, generated code, candidate scoring and failed
   trials are all charged to the budget. Every arm is served at the same caps and
   at matched inference cost.
5. **Confirmation.** One frozen candidate per run, scored on hidden math and one
   unrelated capability at several token budgets. Report accuracy, capped answers,
   tokens, wall time, memory, and paired correct, wrong and capped transitions.
6. **Lineage, only if claimed.** Each accepted checkpoint becomes the next editor,
   compared with repeated editing from the original base. A best-of-many plot does
   not stand in for this.

## Freeze rules

- Implementation, item writing and scoring are separate roles. Hidden items, gold
  answers and the evaluator are out of reach of editing sessions.
- Before any scored run, a pushed protocol commit records input hashes, seeds,
  model revisions, exclusions, budgets, metrics, the practical margin against the
  strongest eligible control, and the multiple-comparison rule.
- The budget unit is declared before the freeze (forward passes, code runs,
  generated tokens or GPU seconds) so that "equal budget" can be checked. The
  paper's session, 20 forward passes and 200 code runs, is the anchor.
- Decoding settings and thinking mode are fixed across every arm.
- Hidden confirmation items are written fresh. The paper's test items come from
  the public DeepScaleR pool, so editing sessions get no network route to
  benchmark material and the record states what each model could have seen.
- The paper names no checkpoint revision. Ours is recorded with its precision and
  quantization, and a miss on +6.6 is reported as "did not reproduce on our
  checkpoint", not as a refutation. No model is downloaded without the owner.
- The unit of replication is the problem and the editor seed, not the sampled
  answer. Intervals are paired. Every attempt is reported and a failed attempt
  spends budget.
- Stop on baseline mismatch, disclosure of holdout material, an exceeded budget or
  broken reproducibility. Keep the failure record. A failed frozen study is not
  rescued by moving its threshold.

## Deliverables

A reproducible bundle: raw receipts, machine-readable scores, scripts and
first-divergence diagnostics. A one-page verdict: what repeated, what beat the
strongest control, what generalized, what remains unproven. If the model-chosen
edit loses to a fixed sweep or only helps capped answers finish, the verdict says
so. Before any paper, the claim is pinned against prior work; the fast-weight
README already names FAAST for closed-form compilation.

## Who owns what

- **Gamma:** protocols, baselines, statistics, deterministic scoring.
- **Doppler:** tensor identity, patch application, reload parity, runtime
  measurements; conversion and quantization are checked against a reference before
  any difference is attributed to an edit.
- **Reploid:** only if its trace capture or bounded scheduling solves a problem. It
  cannot change the evaluator, promote its own checkpoint or route to another model.
- The original checkpoint stays immutable. Each patch records its hash, touched
  tensors, test artifacts, environment, executed path and rollback steps.

## Not decided

- The eligible tensor set and edit families for the discovery track.
- The unrelated capability and its regression limit.
- The practical margin, the number of editor seeds, and GPU hours and dollar caps.
  These follow a noise pilot in stage 2; they are not guessed here.
- Which machine serves 27B at a 16,384-token cap.
