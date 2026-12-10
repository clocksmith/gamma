# Stage 2 compatibility smoke harness

Status: **ready for zero-GPU self-test only (no live model run, no GPU spend).**
Derived from [../smoke_draft/stage1_smoke_harness.py](../smoke_draft/stage1_smoke_harness.py)
(kept untouched for provenance) and aligned with the [Self-Edit v1 plan](../README.md).

## PyTorch-first Stage 2 & claim boundary

Owner decision: adopt **PyTorch-first Stage 2** (`--backend pytorch`, default) to
answer the research question directly — does the published `dt_bias + 0.5` edit
survive a clean reload and change outcomes on the checkpoint we can pin?

Execution sequence under `--backend pytorch`:

1. **(a) Checkpoint identity & exact patch diff:** verify tensor names, `F32`
   `dt_bias` dtypes (both in safetensors headers and after `torch_dtype="auto"`
   load), single-pass binary patch diff, state reset (Check 3), and sequential
   fresh-process reload parity (Check 4). Check 2 (Doppler reference parity) is
   explicitly skipped and logged as `skipped_pytorch_backend`.
2. **(b) Unchanged-vs-unchanged variance:** measure fresh-seed spread on the
   unchanged base checkpoint (`noise_pilot_unchanged_vs_unchanged` in Check 5).
3. **(c) Small paired comparison:** paired base-vs-patched cap-cut table
   separating `CORRECT`, `COMPLETED_WRONG`, `CAPPED`, and `INCOMPLETE_NO_EOS`
   across caps, with greedy (`temperature=0.0`) cut-equivalence verification.

**Claim boundary:** A successful PyTorch-first Stage 2 run supports the research
result **only** and does **not** qualify Doppler. Qwen3.5-27B conversion and
Doppler's full-logits scorer interface remain hard gates for any Doppler claim
(`--backend doppler`), not prerequisites for the PyTorch reference run.

## Defects fixed from `smoke_draft`

| # | `smoke_draft` defect | Stage 2 fix in `stage2_smoke_harness.py` |
| --- | --- | --- |
| 1 | Check 4 opened both patched 27B processes simultaneously | `run_gate4_sequential_reload` closes process 1 in `finally` before opening process 2 (`sequential_process_isolation: true`) |
| 2 | Check 3 evaluated after building patched copy | `evaluate_state_reset_drifts` runs and stops closed before `build_dt_bias_patch_and_overlay` |
| 3 | Check 3 ran 3 orders and skipped overlay reset | Supports all 4 orders including `order4_after_in_session_overlay_reset` (with `--require-overlay-reset` strict mode) |
| 4 | Check 2 scored < 200 tokens (making 99.5% require 100% match) | Default canaries exceed 200 tokens; `evaluate_parity_gate` enforces `--min-parity-tokens` (default `200`) and logs exact token/match counts |
| 5 | Check 5 cut-equivalence ran at `temperature=0.6` | Dedicated greedy (`temperature=0.0`, `topP=1.0`) 32k vs 16k prefix check isolates cap behavior from sampling variance |
| 6 | Check 5 accepted `0.572 +/- 0.14` on 25 problems as a "mechanism verdict" | Default `--baseline-acc-tolerance` tightened to `0.05`; `--eval-tier` explicitly tags `dev_smoke` vs `powered` (`>= 100` problems required for `powered`) |
| 7 | Stopping short of cap without EOS graded as finished | `classify_prefix_at_cap` grades non-EOS early stops as `INCOMPLETE_NO_EOS` in a 4x4 matrix and tracks scorable `\boxed{}` counts separately |
| 8 | Silent fallback when `sympy.parsing.latex` (`antlr4`) cannot load | `probe_latex_parser()` runs upfront and logs `latex_parser_available`, `latex_parser_error`, and `parser_fallback_count` in receipts |
| 9 | `rollback.sh` used JSON quoting | Uses `shlex.quote` for both overlay and base paths |
| 10 | Touched shards read multiple times and loaded fully into RAM | `patch_shard_single_pass` streams each touched shard once, hashing source and patched bytes on the fly |

## Zero-GPU verification

```bash
python3 projects/reconfiguration/self_edit_v1/stage2/stage2_smoke_harness.py --selftest
ruff check projects/reconfiguration/self_edit_v1/stage2/
```

## Stage 2 PyTorch-on-Jupiter plan: NOT APPROVED

> **Status: not approved.** This is a proposal for a separate owner decision. No download, GPU allocation, or spend is authorized until the owner approves the pinned checkpoint SHA and this run sheet. Approving any other study does not approve this one.

| Item | Specification |
| --- | --- |
| Approval scope | Strictly separate from all other studies; covers PyTorch-first Stage 2 smoke only (`--backend pytorch`, research result only; does **not** qualify Doppler). |
| Checkpoint pin | Hugging Face repo `Qwen/Qwen3.5-27B` + exact commit SHA to be pinned before download (`--expected-index-sha256` recorded in receipt); verify BF16 weights with `F32` `linear_attn.dt_bias` both in safetensors headers and after `torch_dtype="auto"` load. |
| Footprint estimate | Disk: ~55 GB for immutable base checkpoint (+ only touched shards copied for patched overlay; untouched files hardlinked). VRAM: ~60-68 GB for 16k-32k context (sequential fresh-process reload ensures only one 27B copy is loaded at a time). |
| Smallest Jupiter smoke scope | Check 1 (identity, tensor names, `F32` `dt_bias` dtypes, single-pass patch diff); Check 3 (4-order state reset before patching); Check 4 (sequential fresh-process patched reload parity); Check 5 (greedy `temperature=0.0` cut-equivalence on 2 items + 10-problem unchanged-vs-unchanged fresh-seed noise pilot + 10-problem paired base-vs-patched comparison at 16,384 cap, `dev_smoke` tier). |
| Cost & wall time | $0 cloud spend (local Jupiter GPU only). Wall time is unmeasured: record tokens/sec from the first approved run before stating one. |

## Blockers before any live run

- **Owner approval** is required before downloading Qwen3.5-27B or allocating GPU compute.
- **Problem file**: Check 5 requires a JSONL file of `{"id", "problem", "answer"}` items (not stored in this repository).
- **Doppler qualification gates (only for `--backend doppler`, NOT prerequisites for `--backend pytorch`)**: verified against Doppler `5c897c1e8`, `src/index.js` exports `doppler`/`load`/`open`/`openCapsule`/`generate` (not `createSession()` or `{ Rig, Run }`), has no Qwen3.5-27B conversion config, and its `scoreTargetSequence` contract takes text (not token IDs), disables thinking, caps targets at 32 tokens, and returns per-token log-probabilities rather than full float32 logits. Qwen3.5-27B conversion and Doppler's full-logits scorer interface remain hard gates before making any Doppler claim.
