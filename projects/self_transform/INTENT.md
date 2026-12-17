# INTENT: Self-Transform Studies

Parent: [Gamma INTENT](../../INTENT.md) · Charter: [CATSCAN.md](CATSCAN.md)

## Need

A local open model on consumer hardware should not stay frozen at generic base performance, nor require gigabytes of duplicate checkpoints, tens of megabytes per task in LoRAs, or minutes of rubric re-prefill every time a user switches tasks mid-conversation.

## North Star

Build a **self-adapting resident Inkling 2 Mini** that learns from user corrections across a large catalog of specialized tasks (`N >= 20`), outperforms both base Inkling and unspecialized larger general models on those recurring workflows, combines or switches skills cleanly mid-chat, checks itself, and cleanly undoes any skill without damaging chat history or unrelated abilities. Whenever a simpler method wins under the full cost ledger, use the simpler method.

## Permanent Invariants vs. Disposable Experiment Parameters

Never conflate scientific rigor with temporary experiment knobs:

- **Permanent evidence invariants (never relax):**
  - Fresh blinded evaluation for any promotion claim (familiar development sets cannot confer Rung 3).
  - Full lifecycle cost accounting (adaptation/fitting, memory, storage, switching, inference, verification, and recovery).
  - Reversible undo that preserves prior conversation state and unrelated capabilities.
  - Fair comparison against the strongest matched alternatives under identical information and resource ceilings.
  - Independent replay from pinned receipts and preserved source closures.
- **Disposable experiment parameters (revisable after any stop; never inherit as permanent Rung 3 prerequisites):**
  - Per-skill byte caps (`512 B`, `16 KiB` vs. `64–256 KiB` Pareto sweeps).
  - Small task counts (`N = 1–4` vs. multi-task `N = 20–50+`).
  - Single-experiment working bars (`5%` single-call speed, `+7` or `+10` draft jumps).
  - Specific operator families, layer/pass masks, or recycled historical fits.

## Rung 3 Standard (Pareto Tradeoff)

Rung 3 requires **one reproducible, decisive Pareto win against the strongest fair alternatives** on a regime that actually reflects the North Star — not micro-optimizing a single pre-cached call or a ceiling-saturated toy panel:

1. **Multi-task scale (`N >= 20` specialized tasks):** Measure accuracy alongside total RAM/storage and mid-chat switch latency across many tasks arriving in mixed order inside live conversations, where KV prefix caching (`O(N)` memory or re-prefill) and full LoRAs face real resource limits.
2. **Online few-shot self-adaptation:** Measure accuracy gained from small streams of user corrections (`10–50` examples per task) under a fixed adaptation-time budget (seconds, not heavy offline fine-tuning).
3. **Pareto curves over hard cliffs:** Sweep compact skill sizes (e.g., `16 KiB`, `64 KiB`, `256 KiB`) against full/Activated LoRA rather than failing silently at one arbitrary byte cap.

### Standard Rival Table

Compare adaptive mechanisms against all applicable rivals under the same hardware and memory ceiling:

- Base Inkling (plain prompt)
- An **unspecialized larger general model** on the same fleet (e.g., Qwen 27B/35B without per-task training) to test the real product thesis
- Prompt caching / retrieval plus simple confidence calibration (and ordinary code where maintainable across tasks)
- Matched standard LoRA and Activated LoRA (charging adaptation time, adapter storage, and switching/rebuild cost)

## Anti-Tunnel-Vision Guardrails

- **Mandatory 2-Miss Regime Audit:** After two consecutive misses or near-misses in the same experimental regime, stop launching variations in that regime and write a short Regime Audit checking whether the *regime* itself (`N = 1–2`, short inputs, ceiling-compressed baseline, starved byte cap) prevents any real win.
- **Mandatory 2-Line Plan Check:** Every new frozen `PLAN.md` begins with:
  1. `North-star link:` how a win advances multi-task self-adaptation from corrections.
  2. `Headroom check:` explicit math showing the target margin is achievable below `100%` against calibrated baselines before spending GPU time.
