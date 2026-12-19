# INTENT: Self-Transform Studies

Parent: [Gamma INTENT](../../INTENT.md) · [Inkling goals](GOALS.md) · Charter: [CATSCAN.md](CATSCAN.md)

## Need

A local open model on consumer hardware should remember what a user taught it when they switch jobs mid-conversation. Returning to a job should require neither a separate model copy nor repeated payment for the same help.

## North Star

Build one **resident Inkling 2 Mini** that learns to predict, verify and improve the consequences of changing its own behavior, becoming increasingly capable and independent through experience.

By owner direction (`2026-12-18`), this track also asks the owner's question, "find the best possible usage of inkling 2", including "inkling 2 vs other inkling 2". We read the second phrase as other configurations of the same checkpoint (pass counts, thinking effort settings, prompts or retrieval against adapters, runtime and quantization choices) and any other provisioned, authorized Inkling 2 checkpoint, compared alongside external models.

Inkling should acquire and combine at least 20 specialties as its first milestone, with a long-term target of [1,000 distinct specialties](SPECIALTIES.md) on one resident model. It should answer locally when capable and seek authorized help through the mesh when the expected benefit justifies the cost. Learning from verified user feedback and verified external answers should reduce the need for help at equal or better quality. Experience acquiring earlier specialties should make unfamiliar ones easier to learn.

Every adaptation must earn its full lifecycle cost and be exactly reversible. Weight edits, shared or compressed history, retrieval, routing and combinations of these are all candidates. Whenever a simpler method — ordinary code, rules, a simpler Inkling 2 configuration, or another model — wins under the full cost ledger, use it.

## Research hypotheses

Can Inkling reorganize its computation to solve a task with less work while preserving its knowledge, conversation and unrelated abilities, and which Inkling 2 operating modes earn a real Pareto win on unfamiliar work? Treat this as four separate questions. Evidence for one does not settle the others.

- **Inkling 2 mode comparison (within-family scope).** On a named unfamiliar job set under matched lifecycle costs, does changing pass count, thinking effort, prompt/retrieval vs. adapters, runtime/quantization, or switching to another provisioned Inkling 2 checkpoint beat default-mode Inkling 2 Mini and matched non-Inkling rivals?
- **Reading a decision ([G2](GOALS.md#g2-intervention)).** Where does information become useful for deciding whether an intervention will help? An early prediction of Inkling's final answer can faithfully reproduce a mistake.
- **Changing behavior ([G3](GOALS.md#g3-learning) and [G4](GOALS.md#g4-specialization)).** Where can a reversible change improve one specialty while preserving what already works? Check both corrections and confirmations on later requests.
- **Learning a strategy ([G5](GOALS.md#g5-recursive-improvement)).** Can experience improve how Inkling chooses what to change and what to preserve, and does that strategy transfer to unfamiliar work?

Keep specific readouts, edits and compute schedules in experiment plans. A shortcut earns credit only for measured improvements in complete results or cost under the same constraints.

### Nonlinear layer folding

Can a specialty change the topology of Inkling's computation by changing how nonlinear operations compose? A [fold](FOLDING.md) could couple features within a layer, reorganize computation across layers, or connect different sites diagonally across depth and recurrent passes. It could enable two separately learned skills to interact in one answer even with every block still running.

Distinguish which signals can interact, how weights transform them and when each operation runs. Test their interactions. In the [owner's wording](GOALS.md#current-owner-priority-2026-12-18), folding includes mixing a layer's own mixture-of-experts buffers and skipping or reusing layers across the net. A skip that fails bounds that skip and leaves other folds open. Choosing a route for a request is not a fold.

## Three decisions to test separately

Use only information available at the time of each decision. Score both alternatives on the same requests. Collect verified outcomes for a teaching sample that includes requests the current policy would skip. Charge for obtaining those outcomes and keep them hidden from the decision they evaluate.

| Decision | When to decide | What to measure |
| --- | --- | --- |
| Consultation | Before sending a request | Compare the final outcome with staying local. Charge every attempt, including failed calls and answers later rejected. |
| Adoption | After receiving an alternative | Compare accepting it with keeping the local answer. Count complete requests repaired and previously correct requests spoiled. |
| Retention | After verifying an answer, before saving a lesson | Score later unfamiliar requests with and without the lesson. Check transfer, regressions and exact undo. |

## Permanent Invariants vs. Disposable Experiment Parameters

### Permanent evidence requirements

- Require fresh blinded evaluation for every promotion. Familiar development cases cannot confer Rung 3 or Rung 4.
- Count adaptation, memory, storage, switching, inference, verification, human intervention and recovery. Include the measured cost of reading internal states, fitting predictors, repeating computation, reconstructing context and consulting other models. Record latency, credits and the cost of sharing context.
- Demonstrate exact undo of any skill while preserving conversation state and unrelated capabilities.
- Compare against the strongest fair alternatives with the same information, permissions, hardware and resource ceilings.
- Require independent replay from pinned receipts and preserved source closures.
- Respect operator grants for disclosure, consultation and adoption of changes. Model scores cannot grant permission or bypass independent evaluation.

### Experiment parameters

Pilot task counts, per-skill byte caps, speed and accuracy targets, operator families and hypotheses about internal signals may change between studies. Keep each frozen study's criteria intact. The multi-task minimum for promotion remains in force.

## Research Milestones (Rung 3 vs. Rung 4)

### The ladder

Rung numbers follow the five-rung research ladder used for every project in this workspace. Score one exact claim at a time. Each rung needs checkable evidence and a stated difference from the closest prior work. A negative result can qualify. Publishing or releasing moves nothing.

| Rung | The claim must show | In this track |
| --- | --- | --- |
| 1. New observation | A previously unrecorded result in a clearly defined setting, with evidence of exactly what happened. | Single measurements, such as [undo reversing all 17 selected vote changes](lesson_toggle/RESULT.md). |
| 2. New understanding | Why a result occurs and when it holds or fails, turned into a usable rule for choosing between approaches. | **Current.** See the reading below. |
| 3. New method | A distinct approach that improves an important tradeoff against the strongest matched alternative. | [Reversible multi-task specialization](#rung-3-reversible-multi-task-specialization-pareto-tradeoff). |
| 4. New capability or principle | A task previously out of reach under comparable constraints, or a principle that holds beyond its first case and guides later work. | [Recursive learning improvement](#rung-4-recursive-learning-improvement). |
| 5. Breakthrough | A major limitation removed or an open question settled, in a form others can check and use. | No target set. The [proposal file](ST_NEXT_ROADMAP.json) tags three long-range candidates `rung_5_beyond`. |

**What Rung 2 covers here.** This paragraph is our reading. No record states what earned the rung. The [matched-state study](../../docs/papers/self-transform-matched-state/README.md) explained a gain: against matched continued training its first test's incremental effect was +0.35% with reset history and −1.19% with retained history, where the gain over stopping was 25.97%. The Inkling studies explain when a reversible edit fails to pay. [Different sites can carry the same skill](inkling_warp_v15/ROADMAP.md). Exact removal restores stored state and cannot protect [an answer given while a change is active](inkling_warp_v15/EXCHANGE-RESULT.md). No edit has passed a frozen screen against stored examples, retrieval or ordinary code at full cost. Rung 3 needs one such pass on fresh blinded work.

**Strategy records.** [FOLDING.md](FOLDING.md) holds the current hypotheses for G4 and G5. The [study decisions](inkling_warp_v15/ROADMAP.md) record an outcome for each of ten ranked questions, and the [scorecard](inkling_warp_v15/RUNG.md) says what would move those workloads past Rung 2. The [proposal file](ST_NEXT_ROADMAP.json) lists ten proposals dated `2026-12-15`, status proposed. The decisions cite a private merged roadmap by hash, which is a different file, and the two number their items differently. Matched by content, which is our reading, proposals M1 to M8 and M10 correspond to decision rows 7, 4, 3, 5, 8, 9, 2, 6 and 10. M9, the autonomous compiler, was not run because no selector qualified. Decision row 1, removing work from the recurrent graph, has no single counterpart in the file.

### Rung 3: Reversible Multi-Task Specialization (Pareto Tradeoff)

Rung 3 requires **one reproducible, decisive Pareto win against the strongest fair alternatives** on fresh blinded requests across `N >= 20` recurring jobs interleaved in live conversations.

1. Demonstrate local specialization with external calls disabled. Report complete-request accuracy, RAM, storage, mid-chat switch latency and exact undo separately for local and assisted evaluation. Charge each method for any external help it used during learning.
2. Measure online learning from 10-50 verified examples per job under a fixed adaptation budget measured in seconds.
3. Compare quality and full lifecycle costs across resource budgets. A compact skill study might compare 16, 64 and 256 KiB per job against standard and Activated LoRA.

### Rung 4: Recursive Learning Improvement

Rung 4 additionally requires **causal A-to-B-to-C evidence**. Show that the revised learner (B) improves on the original (A). Then isolate how much B's changed learning strategy contributes to further improvement on unfamiliar specialties (C).

Compare with two otherwise identical learners. One keeps A's strategy frozen throughout. The other can adapt within each group of jobs but resets only its strategy between groups. All three retain learned specialties. Match feedback opportunities, time, memory and compute budgets. Require the advantage to transfer across fresh groups of jobs.

## Three Tracked Curves Over Experience

Compare successive periods at matched task mix and difficulty.

- **Capability** tracks complete-request quality on unfamiliar blinded cases.
- **Independence** requires declining external consultations per request at matched or improving quality. Report context shared and credits spent per request alongside the call rate.
- **Learning efficiency** tracks the feedback, time and compute needed to reach a fixed quality target on unfamiliar specialties.

## Standard Rival Table

Include all applicable rivals under matched constraints.

| Rival | Comparison |
| --- | --- |
| Base Inkling | Measure the gain over a plain default-mode prompt. |
| Other Inkling 2 Mini modes | Compare pass budgets, thinking effort settings, prompt/retrieval vs. adapters, and runtime/quantization choices on the same checkpoint under matched lifecycle cost. |
| Other provisioned Inkling 2 variants | Where another Inkling 2 checkpoint or sibling is provisioned and authorized, measure both standalone ceilings and teacher rescue headroom against Inkling 2 Mini. |
| Unspecialized larger model (fleet or authorized API) | Report standalone accuracy and count requests each model alone solves, even when the larger model scores lower overall. Screen dense local peers or authorized helpers on a separate development split when a stronger teacher is needed. |
| Cached prompts, retrieval and ordinary code | Include simple confidence calibration and rules where maintainable. Charge for preparing them. |
| Cached examples with selective deferral | Route by confidence threshold or logit margin under the same consultation budget. |
| Standard LoRA and Activated LoRA | Include fitting time, adapter storage, switching and rebuild costs. |

## Anti-Tunnel-Vision Guardrails

After two consecutive misses or near-misses in the same regime, stop launching variations and write a short **Regime Audit**. Check task scale, budget limits, baseline strength and how many errors the available interventions can repair without introducing new ones.

Begin every frozen `PLAN.md` with two lines.

1. `North-star link:` State how a win advances multi-task adaptation, best Inkling 2 usage on unfamiliar work, independence at matched quality or learning efficiency.
2. `Headroom check:` Before spending GPU time or building a full loop, quantify the margin on development jobs kept apart from every evaluation job and blind reserve. Show that calibrated baselines leave attainable headroom below 100%. A proposed helper or alternative mode must lead base Inkling by at least three paired standard errors, where one error is the square root of repairs plus losses, on one development set. It must lead again on a second, separately written set. For deferral, bound out-of-sample repairs minus regressions under a feasible non-oracle routing and adoption policy, charging consultation and context costs. In-sample counts and hindsight choices give only an upper bound.
