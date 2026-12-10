# Self-edit v1: does a model's choice of weight edit beat a fixed search?

Status: **plan only, 2026-12-10.** Nothing has run. The placebo, finishing,
trained-comparator, noise, budget-unit, exposure and checkpoint items were
proposed by agent sessions the same day; they are not owner direction. No protocol is frozen, no GPU
is reserved and no study is registered in
[EXPERIMENTS.md](../../distillation/wgsl/EXPERIMENTS.md) yet. This file holds the
goal, the plan and the audit of the paper we are answering. It follows the
[experiment standard](../../distillation/wgsl/EXPERIMENT-PROTOCOL.md) and sits at
[roadmap](../../distillation/wgsl/RECONFIGURATION-ROADMAP.md) rung 6, with one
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
| 27B base 57.2%, edited 63.8%, +6.6 [5.0, 8.1], 490 problems, 8 answers each, same seeds | Tab. 13, App. D.3 |
| The edit: time-step bias +0.5 in all 48 linear-attention layers. Tensor names are not given | Sec. 3.6, Tab. 13 |
| Cap 16,384 new tokens on the 490-problem test; the session's own tests used 4,096 | App. D.3, E.9 |
| Answers that ran out of tokens: base 33.6%, edited 26.1% | App. E.9 |
| Answer-level pairs: 439 right only with the edit, 182 right only without | Tab. 13 |
| It is the best of eight second-protocol sessions (seeds 0 to 7). Three submitted, five withdrew. The others that were scored: +0.5 (not significant) and +4.0 | Tab. 13 |
| Two sessions under an earlier version of the protocol, and three stopped sessions, are not counted | App. E.9, D.3 |
| The first protocol's edit gained +1.1 (p 0.038) | Tab. 8 |
| Every session starts from the base weights. No edit is stacked on another, and no edited model edits itself | Fig. 1, App. E.9, App. A |
| No random-edit, fixed-sweep, concise-prompt, larger-cap or regression control was found | whole paper |
| No code, checkpoint, patch or per-problem output was found. No checkpoint revision is stated | whole paper |

Derived from those numbers, not stated in the paper: of 3,920 answers per model,
the edit nets about 257 more correct (439 minus 182) and about 294 fewer capped
(7.5 points). The gain in correct answers is no larger than the drop in capped
answers. That is consistent with the whole gain being answers that now finish; it
does not prove it, because the paper gives no table of correct, wrong and capped
transitions.

**Consequence for the first stage.** With no per-problem outputs released, a
zero-GPU replay of their paired outcomes is not possible. The zero-GPU stage is
limited to this audit, a check for artifacts released since, and the audit of our
own receipts below.

## What we already have

Verified in this repository:

- **Channel gain** (rule ours, applied at inference, base checkpoint untouched).
  9B: base and every gain or control arm 0/16, trained adapter 11/16; every
  non-adapter output failed the shader interface before compilation, so numerical
  accuracy was never measured. 27B cross-domain replay: all four conditions 4/6.
  [9B](../../distillation/wgsl/channel_gain/CONFIRMATION-RESULTS-04.md),
  [27B](../cross_domain_screen/REPLAY-RESULTS-01.md).
- **SwiGLU fast weights** (closed-form low-rank update, no gradient steps). On
  development tables the update with the table removed scored 739/768, the base
  with the table 700/768, and a plain readout 747/768. One model, development
  only, not sealed. The simpler readout won.
  [v5](../query_swiglu_fastweight_v5/README.md).

Not yet re-read for this plan, and so not cited as evidence here: the
Self-Transform manuscript and matched-state receipts (the claim to check is that
its apparent self-improvement mostly disappeared against an equal-budget
fixed-rule baseline), the Doppler runtime paths, and the Inkling adapter result.

## Stages

Each stage ends with a written result. A later stage starts only after the one
before it, and anything billable only after the owner approves it.

1. **Source audit, zero GPU.** Finish the second read of the paper; look for
   released artifacts; audit our own receipts with exact commits, files and lines:
   what ran, what failed before evaluation, what never reached sealed confirmation.
2. **Compatibility smoke.** Verify checkpoint identity and conversion against a
   reference, reproduce base behavior on a small sample, and apply the published
   bias edit once. Stop if the baseline does not match. Show every arm's output
   reaching the scorer, and count unscorable outputs apart from wrong ones; the
   9B channel-gain study measured its wrapper because nothing got that far. Then
   score the unchanged model against itself on fresh seeds. The paper samples at
   temperature 0.6 with thinking on and says reruns diverge, so the margin and
   seed counts come from that measured spread. An unrun
   [draft harness](smoke_draft/README.md) for this stage is filed as received; it
   does not start against Doppler as it stands.
3. **Hindsight control.** A fixed sweep around the published bias. This tests
   whether choosing adds anything once the knob is known. It is not discovery.
4. **Discovery track, frozen first.** Neither the model nor the search starts with
   the winning location marked. Arms:
   - unchanged weights;
   - unchanged weights with a frozen concise-answer prompt;
   - fixed or random search at equal budget, with its script and trace kept;
   - a deterministic activation-derived edit;
   - model-chosen edit;
   - a placebo edit: same tensors and size as the candidate, with sign or layer
     assignment randomized. It separates "this direction helps" from "any nudge
     of that size shortens answers". A random search is a search arm, not this;
   - finishing controls that leave the weights alone: thinking off or a thinking
     budget, and a stop bias at decoding. If one matches the edit, the result is
     a serving setting;
   - a trained comparator: the same bias terms tuned by gradient on the same
     practice examples at the same budget. Training needs the owner's approval.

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
