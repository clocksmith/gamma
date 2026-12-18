# INTENT: Self-Transform Studies

Parent: [Gamma INTENT](../../INTENT.md) · Charter: [CATSCAN.md](CATSCAN.md)

## Need

A local open model on consumer hardware should not stay frozen at generic base performance, remain permanently dependent on paid external consultations for recurring work, or require gigabytes of duplicate checkpoints, tens of megabytes per task in LoRAs, or minutes of rubric re-prefill every time a user switches tasks mid-conversation.

## North Star

Build one **resident Inkling 2 Mini** that learns from experience, acquires and combines many specialties (`N >= 20`), and progressively improves its ability to learn.

It answers locally when capable, selectively seeks authorized external assistance when beneficial, learns from verified user feedback and verified external answers, and becomes increasingly independent while maintaining or improving quality.

Every adaptation must earn its full lifecycle cost, remain exactly reversible, and preserve conversation state and unrelated capabilities. Adaptation mechanisms remain open (weight edits, shared or compact state, retrieval, routing/deferral, or hybrids); whenever a simpler method wins under the full cost ledger, use the simpler method.

## Permanent Invariants vs. Disposable Experiment Parameters

Never conflate scientific rigor with temporary experiment knobs:

- **Permanent evidence invariants (never relax):**
  - Fresh blinded evaluation for any promotion claim (familiar development sets cannot confer Rung 3 or Rung 4).
  - Full lifecycle cost accounting (adaptation/fitting, memory, storage, switching, inference, verification, recovery, plus external consultation latency, credits, and context-disclosure overhead).
  - Reversible undo that preserves prior conversation state and unrelated capabilities.
  - Fair comparison against the strongest matched alternatives under identical information, authorization, and resource ceilings.
  - Independent replay from pinned receipts and preserved source closures, with explicit adoption authority (learned signals cannot bypass independent evaluation or operator grants).
- **Disposable experiment parameters (revisable after any stop; never inherit as permanent Rung 3 prerequisites):**
  - Per-skill byte caps (`512 B`, `16 KiB` vs. `64-256 KiB` Pareto sweeps).
  - Small task counts (`N = 1-4` vs. multi-task `N = 20-50+`).
  - Single-experiment working bars (`5%` single-call speed, `+7` or `+10` draft jumps).
  - Specific operator families, layer/pass masks, internal decision-signal hypotheses, or recycled historical fits.

## Research Milestones (Rung 3 vs. Rung 4)

### Rung 3: Reversible Multi-Task Specialization (Pareto Tradeoff)

Rung 3 requires **one reproducible, decisive Pareto win against the strongest fair alternatives** under matched lifecycle costs on a fresh blinded regime that reflects the North Star across at least 20 jobs — not micro-optimizing a single pre-cached call or a ceiling-saturated toy panel:

1. **Standalone local capability measured independently:** Selective deferral cannot substitute for or conceal local specialization. Standalone local accuracy, RAM/storage, mid-chat switch latency, and exact undo across `N >= 20` recurring jobs must be reported independently alongside any hybrid local-plus-deferral policy.
2. **Multi-task scale (`N >= 20` specialized tasks):** Measure accuracy alongside total RAM/storage and mid-chat switch latency across many tasks arriving in mixed order inside live conversations, where KV prefix caching (`O(N)` memory or re-prefill) and full LoRAs face real resource limits.
3. **Online few-shot self-adaptation:** Measure accuracy gained from small streams of verified user corrections and verified external answers (`10-50` examples per task) under a fixed adaptation-time budget (seconds, not heavy offline fine-tuning).
4. **Pareto curves over hard cliffs:** Sweep across mechanisms and compact skill budgets (e.g., `16 KiB`, `64 KiB`, `256 KiB`, shared history state, retrieval, and deferral) against full/Activated LoRA rather than failing silently at one arbitrary byte cap.

### Rung 4: Recursive Learning Improvement

Rung 4 requires demonstrating that Inkling **improves its ability to acquire unfamiliar specialties through experience learning previous ones**:

- Establish **causal A-to-B-to-C evidence** alongside fresh-task transfer: B improves on A, and its changed learning or decision machinery measurably contributes to C.
- Compare against an **identical learner whose learning strategy remains frozen** under matched feedback and compute budgets (aligning with Reploid's evidence standard).

## Three Tracked Curves Over Experience

Measure progress along three distinct curves rather than collapsing them into one number:

- **Capability:** quality on unfamiliar blinded requests.
- **Independence:** external consultations, shared context, and credits consumed at **matched quality** (a declining consultation rate alone proves nothing if quality falls).
- **Learning efficiency:** verified feedback, compute, and resources required to acquire unfamiliar specialties.

### Standard Rival Table

Compare adaptive mechanisms against all applicable rivals under the same hardware, authorization, and memory ceiling:

- Base Inkling (plain prompt)
- An **unspecialized larger general model** on the same fleet (e.g., Qwen 27B/35B without per-task training), measuring both standalone accuracy and complementary competence
- Prompt caching / retrieval plus simple confidence calibration (and ordinary code where maintainable across tasks)
- **Simple confidence-threshold / logit-margin routing** to the larger model (paired with cached examples where applicable), charging all consultation, latency, and context-sharing costs
- Matched standard LoRA and Activated LoRA (charging adaptation time, adapter storage, and switching/rebuild cost)

## Anti-Tunnel-Vision Guardrails

- **Mandatory 2-Miss Regime Audit:** After two consecutive misses or near-misses in the same experimental regime, stop launching variations in that regime and write a short Regime Audit checking whether the *regime* itself (`N = 1-2`, short inputs, ceiling-compressed baseline, starved byte cap, or unfavorable rescue-to-regression asymmetry) prevents any real win.
- **Mandatory 2-Line Plan Check:** Every new frozen `PLAN.md` begins with:
  1. `North-star link:` how a win advances multi-task self-adaptation, independence at matched quality, or learning efficiency from verified experience.
  2. `Headroom check:` explicit math showing the target margin is achievable below `100%` against calibrated baselines before spending GPU time; for selective deferral, bound **net rescues minus regressions** under a non-oracle router (charging context-sharing overhead) rather than raw oracle union alone.
