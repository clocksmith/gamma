# Self-Transform

## North Star

**Turn a working LoRA specialist into a compact, reversible function on
Inkling 2 Mini’s weights.** Find which changes give the model the skill.
Reverse-engineer functions that reproduce those changes at the layer.
Remove the LoRA and show that Inkling still solves fresh requests.

<!-- Owner confirmation, 2026-12-19, on reverse-engineering a compact reversible
function that reproduces the useful behavior of a larger learned weight update:
"YES THATS THE GOAL AND THE INTENT TO START WITH" -->

Follow the [ordered research goals](README.md#execution-order), starting with
self-awareness. For [specialization](README.md#g4-specialization), qualify one
skill before scaling. Test several
transcendental functions and their compositions against simpler edits.
Stock Inkling is the control. A smaller function earns its place only if
the specialist’s advantage survives and the full cost comparison favors it.

One resident model on consumer hardware should switch and combine skills
mid-chat, check its work and undo any skill exactly. Prove this across
**at least 20 recurring jobs**, then work toward [1,000](SPECIALTIES.md).

Eventually, Inkling should **discover better transformations itself**.
It should decide when to change, learn from verified user feedback and
authorized outside help, and need less help as it learns new jobs.

**If a simpler method wins at full cost, use it.**

## Permanent evidence requirements

These are for claiming a result, not for starting work. [What done
means](README.md#what-done-means) says which checks each step needs.

- **Test fresh work.** Freeze the method, cases, scoring and criteria before
  evaluation. Use independently authored blind cases, independent scoring
  and replay from pinned source and receipts for promotion.
- **Score complete answers.** Count repairs and regressions on the same
  requests. A closer layer response alone cannot establish a skill.
- **Protect the rest of the model.** Test unrelated abilities while the
  change is active. After removal, verify exact weight and runtime restoration
  and compare the conversation and remaining skills with a clean replay.
- **Charge the full lifecycle.** Report preparation and use separately.
  Include the teacher, search, fitting, storage, peak RAM, switching, inference,
  human effort, verification, context rebuild and undo. Charge every outside
  call, including failures and rejected replies, for latency, credits and
  context shared.
- **Match conditions.** Give rivals the same information, permissions,
  hardware and resource limits. Respect operator grants for sharing data,
  consulting a model and applying changes.

## Standard Rival Table

| Compare with | What to include |
| --- | --- |
| Stock Inkling 2 Mini | Default prompt and the strongest thinking-enabled setting. Match prompt and thinking budget when isolating an edit. |
| Other Inkling 2 configurations | Pass count, effort, runtime, quantization and other authorized, provisioned checkpoints. |
| Source LoRA and simpler weight changes | Standard and Activated LoRA, quantized low-rank updates, translation and rotation at matched budgets. |
| Ordinary solutions | Code, rules, cached prompts and examples, retrieval and compressed history. Include preparation and warm reuse. |
| Larger unspecialized model | Standalone quality and which requests each model alone solves, even when the larger model trails overall. |
| Selective deferral | Cached examples plus a confidence threshold or logit margin under the same call budget. |

## Research milestones (Rung 3 vs. Rung 4)

### The ladder

**Current standing is Rung 2.** The [evidence](README.md#where-the-evidence-stands)
explains why some edits failed. A competitive replacement remains open.

1. **Observation.** Document a new result in a defined setting.
2. **Understanding.** Explain when and why it holds or fails.
3. **Method.** Win a meaningful tradeoff against the strongest fair rival.
4. **Capability or principle.** Establish a new capability or a principle
   that transfers beyond the original case.
5. **Breakthrough.** Remove a major limitation or settle an open question
   in a way others can verify and use.

Judge each claim against prior work. A negative result can advance
understanding. Publication alone changes no rung.

### Rung 3. Reversible multi-task specialization (Pareto tradeoff)

Show a decisive, reproducible win on fresh blinded requests across
`N >= 20` recurring jobs interleaved in live conversations. Beat the
strongest matched alternatives on quality at equal full cost or on full
cost at equal quality. Compare across budgets. Report complete answers,
RAM, storage, switch latency and independent undo.

Prove local operation with outside calls disabled. Report assisted results
separately. Prepared transformations qualify. In the separate [online
learning study](README.md#g3-learning), measure learning from 10–50 verified
examples per job under a fixed time budget in seconds.

### Rung 4. Recursive learning improvement

Add causal A-to-B-to-C evidence. Show that learner B improves on A, then
isolate how B’s revised strategy helps it learn unfamiliar specialties at C.
Compare with a frozen strategy and one that resets between job groups.
All three learners keep their skills and receive matched feedback
opportunities, time, memory and compute. Repeat on fresh groups.

## Anti-Tunnel-Vision Guardrails

Begin every frozen `PLAN.md` with two lines.

1. **North-star link** — Name the goal and what a win would establish.
2. **Headroom check** — State the gain still possible over stock on separate
   development jobs. A LoRA that beats stock there is enough to start fitting.
   Keep evaluation jobs and blind reserves untouched.

For a proposed helper or alternative operating mode, require a net lead of
at least `3 × sqrt(repairs + losses)` over base Inkling on one development
set and a lead on a second independently written set. For deferral, bound
net repairs on unseen cases under a feasible routing and adoption policy
with all costs charged. Hindsight gives only a ceiling.

After two consecutive misses or near-misses in the same setting, pause
variations for a **Regime Audit**. Check task scale, budget limits, baseline
strength and repairable errors. Pilot sizes, byte caps and speed targets
can change between studies. Keep frozen criteria intact.

[Goals and evidence](README.md#project-goals) · [Study index](README.md) · [Charter](CATSCAN.md) · [Gamma intent](../../INTENT.md)
