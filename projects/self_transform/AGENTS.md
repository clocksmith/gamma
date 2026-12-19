# Self-transform studies

Follow [Gamma's instructions](../../AGENTS.md), [Self-Transform INTENT](INTENT.md),
and [CATSCAN](CATSCAN.md). Use the [family index](README.md) for Node and Python
test commands.

## Interpreting Inkling 2 research

- Read [INTENT](INTENT.md) for the research question and evidence requirements,
  [GOALS](GOALS.md) for the owner's priorities and gaps, and the relevant
  strategy and study records. When direction changes, record the dated owner
  wording in the document that owns the decision. Label interpretations and
  proposed implementations separately. Link back to that source in summaries.
- Preserve what a new idea changes, which constraints it keeps, what would
  distinguish it from a simpler mechanism and which parts remain open. For
  [nonlinear layer folding](FOLDING.md), the topology question concerns how
  operations compose within and across layers, including diagonal connections
  and recurrent passes. Trace the dependencies before and after the change.
  In the owner's wording it includes mixing a layer's own mixture-of-experts
  buffers and skipping or reusing layers. A failed skip bounds that skip,
  not folding. Choosing a route for a request is not a fold.
- Check the operator, frozen plan and measured outcomes before generalizing.
  Name the tested case, strongest rival and limits. Distinguish two skills
  active on separate requests from one answer requiring both, exact removal
  from behavior while active, and a hand-designed change from a learned
  strategy. Preserve these distinctions in plans, reports and handoffs.
  An unsuccessful implementation bounds the claim it actually tested.

## Preservation & Reproducibility

- Preserve pinned operators, workers, protocols, and receipt hashes when moving files.
- New runs use fresh output paths and retain the full source closure.
- Keep all blind reserves sealed until explicitly authorized by a frozen promotion gate.

## Anti-Narrowing Research Rules

1. **Separate invariants from disposable knobs:** Keep evidence invariants permanent (fresh blinded eval, full lifecycle cost ledger, reversible undo preserving chat and unrelated abilities, fair strong rivals, independent replay). Treat byte caps (`16 KiB`), task counts (`N = 1–2`), single-call speed bars (`5%`), and fixed draft-count jumps (`+7` / `+10`) as disposable per-experiment parameters — never carry them forward as permanent Rung 3 prerequisites.
2. **2-Miss Mandatory Regime Audit:** After two consecutive misses or near-misses in the same experimental regime, stop micro-tuning inside that regime and write a short Regime Audit (checking task count `N`, headroom below ceiling, and byte-cap starvation) before launching a 3rd run.
3. **Define Rung 3 as a Pareto win across real tradeoffs:** Favor multi-task scale (`N >= 20` specialized tasks switching mid-chat), rapid few-shot self-adaptation from `10–50` user corrections under a fixed time budget, and size-vs-quality-vs-speed Pareto sweeps (`16 KiB` / `64 KiB` / `256 KiB` vs. Activated LoRA) over single-point cliff tests.
4. **Include a larger generic model in the standard rival table:** Compare self-adapted Inkling not only against itself (prompting, retrieval, calibration, matched Activated LoRA) but also against an unspecialized larger general model (e.g. Qwen 27B/35B on the same hardware) to measure the real product win.
5. **Require a 2-line Goal & Headroom Check at the top of every frozen `PLAN.md`:** State (a) how a win advances multi-task self-adaptation from user corrections, and (b) explicit headroom math proving the target margin fits cleanly below `100%` against calibrated baselines before spending GPU compute.
