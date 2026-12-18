# INTENT: Self-Transform Studies

Parent: [Gamma INTENT](../../INTENT.md) · [Inkling goals](GOALS.md) · Charter: [CATSCAN.md](CATSCAN.md)

## Need

A local open model on consumer hardware should remember what a user taught it when they switch jobs mid-conversation. Returning to a job should require neither a separate model copy nor repeated payment for the same help.

## North Star

Build one **resident Inkling 2 Mini** that learns to predict, verify and improve the consequences of changing its own behavior, becoming increasingly capable and independent through experience—and discover the **best possible usage of Inkling 2** across its own operating modes, task domains and sibling models.

Inkling should acquire and combine at least 20 specialties. It should answer locally when capable and seek authorized help through the mesh when the expected benefit justifies the cost. Learning from verified user feedback and verified external answers should reduce the need for help at equal or better quality. Experience acquiring earlier specialties should make unfamiliar ones easier to learn.

Compare Inkling 2 Mini both against **other ways of running Inkling 2** (different loop/pass budgets, direct vs. thinking or tool-use generation, long-context prompts vs. retrieval vs. adapters, and fast quantized/GPU runtimes) and against **larger Inkling 2 siblings** and matched non-Inkling models. Every adaptation must earn its full lifecycle cost and be exactly reversible. Weight edits, shared or compressed history, retrieval, routing and combinations of these are all candidates. Whenever a simpler Inkling 2 mode or another model wins under the full cost ledger, treat that as a decisive finding and use it.

## Research hypotheses

Can Inkling reorganize its computation to solve a task with less work while preserving its knowledge, conversation and unrelated abilities, and where does Inkling 2 Mini actually deliver its strongest quality-per-cost? Treat this as four separate questions. Evidence for one does not settle the others.

- **Best usage of Inkling 2 ([G0](GOALS.md#g0-best-usage-of-inkling-2)).** Across Inkling 2 Mini's own levers (loop/pass count, reasoning effort, 1M-token context vs. retrieval vs. LoRA/Activated LoRA, and fast runtimes), non-Inkling peers and larger Inkling 2 siblings, which workloads and modes earn a real Pareto win?
- **Reading a decision ([G2](GOALS.md#g2-intervention)).** Where does information become useful for deciding whether an intervention will help? An early prediction of Inkling's final answer can faithfully reproduce a mistake.
- **Changing behavior ([G3](GOALS.md#g3-learning) and [G4](GOALS.md#g4-specialization)).** Where can a reversible change improve one specialty while preserving what already works? Check both corrections and confirmations on later requests.
- **Learning a strategy ([G5](GOALS.md#g5-recursive-improvement)).** Can experience improve how Inkling chooses what to change and what to preserve, and does that strategy transfer to unfamiliar work?

Keep specific readouts, edits and compute schedules in experiment plans. A shortcut earns credit only for measured improvements in complete results or cost under the same constraints.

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
| Other Inkling 2 Mini modes | Compare loop/pass budgets (fewer, default or extra passes), direct vs. thinking/tool-use generation, and runtime/quantization choices on the same checkpoint under matched cost. |
| Larger Inkling 2 siblings | Compare against larger same-family models (e.g., Inkling 2 Small) where authorized, measuring both standalone ceilings and teacher rescue headroom. |
| Unspecialized larger model (fleet or authorized API) | Report standalone accuracy and count requests each model alone solves, even when the larger model scores lower overall. Screen dense local peers or authorized frontier helpers upfront when a stronger teacher is needed. |
| Cached prompts, retrieval and ordinary code | Include simple confidence calibration and rules where maintainable. Charge for preparing them. |
| Cached examples with selective deferral | Route by confidence threshold or logit margin under the same consultation budget. |
| Standard LoRA and Activated LoRA | Include fitting time, adapter storage, switching and rebuild costs. |

## Anti-Tunnel-Vision Guardrails

After two consecutive misses or near-misses in the same regime, stop launching variations and write a short **Regime Audit**. Check task scale, budget limits, baseline strength and how many errors the available interventions can repair without introducing new ones.

Begin every frozen `PLAN.md` with two lines.

1. `North-star link:` State how a win advances best usage of Inkling 2, multi-task adaptation, independence at matched quality or learning efficiency.
2. `Headroom check:` Before spending GPU time or building a full loop, quantify the margin available over calibrated baselines and verify on a cheap screen that any proposed helper actually outperforms base Inkling on the target jobs. Show that any accuracy target is attainable below 100%. For deferral, bound repairs minus regressions under a feasible routing and adoption policy, including consultation and context costs. Perfect choices made in hindsight give only an upper bound.
