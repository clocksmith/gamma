# Stage 2 compatibility smoke harness

**The BF16 Jupiter rerun passed Checks 1, 3, and 4 and completed the
256-token greedy comparison.** Check 5 remains pending after short throughput
and forced-prefix tests of PyTorch and Vulkan.
See the [rerun receipt](#jupiter-bf16-rerun-on-2026-12-10).
Derived from [../smoke_draft/stage1_smoke_harness.py](../smoke_draft/stage1_smoke_harness.py)
(kept untouched for provenance) and aligned with the [Self-Edit v1 plan](../README.md).

## PyTorch-first Stage 2 & claim boundary

Owner decision: adopt **PyTorch-first Stage 2** (`--backend pytorch`, default) to
answer the research question directly — does the published `dt_bias + 0.5` edit
survive a clean reload and change outcomes on the checkpoint we can pin?

Execution sequence under `--backend pytorch`:

1. **(a) Checkpoint identity and patch diff.** Verify the tensor names and BF16
   `dt_bias` dtype in the safetensors headers and after loading with
   `torch_dtype="auto"`. Run the state-reset probes (Check 3), build the
   single-pass binary patch, and verify sequential fresh-process reload
   parity (Check 4). The receipt records Doppler reference parity (Check 2)
   as `skipped_pytorch_backend`.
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

## Original PyTorch-on-Jupiter proposal

This proposal records the assumptions before the first Jupiter run. The run
entries below record the checkpoint and scope the owner approved.

| Item | Specification |
| --- | --- |
| Approval scope | Strictly separate from all other studies; covers PyTorch-first Stage 2 smoke only (`--backend pytorch`, research result only; does **not** qualify Doppler). |
| Checkpoint pin | `Qwen/Qwen3.5-27B@81a287ca484a5e71148f5beb7f367bb5286d70f9`. Pass `--expected-index-sha256 b3737e9d00bda0e37f0b873629d98bf9b407bef35735b9193c23d9844bcc96a6`. The plan expected `F32` `linear_attn.dt_bias`; the headers of this revision and of `b7ca741b` store all 48 as `BF16` (only `A_log` is `F32`). |
| Footprint estimate | Disk: ~55 GB for immutable base checkpoint (+ only touched shards copied for patched overlay; untouched files hardlinked). VRAM: ~60-68 GB for 16k-32k context (sequential fresh-process reload ensures only one 27B copy is loaded at a time). |
| Smallest Jupiter smoke scope | Check 1 (identity, tensor names, `F32` `dt_bias` dtypes, single-pass patch diff); Check 3 (4-order state reset before patching); Check 4 (sequential fresh-process patched reload parity); Check 5 (greedy `temperature=0.0` cut-equivalence on 2 items + 10-problem unchanged-vs-unchanged fresh-seed noise pilot + 10-problem paired base-vs-patched comparison at 16,384 cap, `dev_smoke` tier). |
| Cost & wall time | $0 cloud spend (local Jupiter GPU only). Wall time is unmeasured: record tokens/sec from the first approved run before stating one. |

### Jupiter preflight on 2026-12-10

- The pinned index lists 48 `linear_attn.dt_bias` tensors in a single 2.15 GB
  shard. Total indexed weights are 55.56 GB. The checkpoint filesystem had
  313 GB free. The GPU probe loaded no weights. [Pinned safetensors index](https://huggingface.co/Qwen/Qwen3.5-27B/blob/81a287ca484a5e71148f5beb7f367bb5286d70f9/model.safetensors.index.json).
- The existing Gamma `.venv_rocm` passed FP32 and BF16 matrix multiplication
  without an override on `gfx1151`. Python was 3.14.4, PyTorch 2.12.1+rocm7.2,
  HIP 7.2.53211, and Transformers 5.13.1 with the Qwen3.5 loader importable.
  The ROCm 7.1 environment segfaulted both with and without
  `HSA_OVERRIDE_GFX_VERSION=11.0.0`.
- The GPU reported 65.95 GB (61.4 GiB) shared memory via PyTorch and 512 MiB
  dedicated VRAM via ROCm SMI. Full-checkpoint residency and 32k generation
  remain unverified. Use the checkpoint filesystem for the model and overlay.
- Check 5's development fixture has ten deterministic text-only problems with
  integer answers from the public DeepScaleR pool. On Jupiter,
  `self-edit-stage2-preflight/inputs.json` records the
  source revision, row IDs and verified JSONL digest. The same private root
  contains `dev-smoke-problems.jsonl` and the isolated `pydeps/` overlay, which
  provides the verified SymPy LaTeX parser dependency. Use `--max-problems 10`
  and add that overlay to `PYTHONPATH` for the approved smoke.
  [DeepScaleR dataset revision](https://huggingface.co/datasets/agentica-org/DeepScaleR-Preview-Dataset/tree/b6ae8c60f5c1f2b594e2140b91c49c9ad0949e29).

### Jupiter run on 2026-12-10

The owner approved the run on 2026-12-10. It used the harness from Gamma
`31438173a` (SHA-256 `216621c5…`) with `--backend pytorch`, on Jupiter's
existing local snapshot `Qwen/Qwen3.5-27B@b7ca741b86de18df552fd2cc952861e04621a4bd`.
Its index SHA-256 is `b3737e9d…`, the same file as `81a287ca`. No weights were
downloaded. The base checkpoint was read only.

- **Check 1 stopped the run after 63 s:**
  `model.language_model.layers.0.linear_attn.dt_bias has dtype=BF16, expected F32`.
  All 48 `dt_bias` tensors are `BF16` in the headers; all 48 `A_log` are `F32`.
  HTTP range reads of the `81a287ca` headers show the same. The plan's premise
  of an `F32` `dt_bias` is false for every published revision, so no patch,
  overlay, reload or sampled answer exists.
- **Runtime measured separately** with AMD's `gfx1151` PyTorch
  2.11.0+rocm7.13.0a20260426 and Transformers 5.27.0, outside the harness:
  - Load: 98 s from the models drive, 55.0 GB peak GPU memory.
  - Greedy decoding: about 2.8 tokens/s over 256 tokens, on Transformers'
    PyTorch fallback (no `causal-conv1d` build).
  - Loading `torch_dtype="auto"` kept `dt_bias` in BF16.
  - Transformers fetched small `kernels-community` kernel repositories from the
    Hub on first load.
- **Check 5 is out of the smoke budget at this speed.** It plans 4 greedy runs
  and 60 sampled answers, each up to 32,768 new tokens. At 2.8 tokens/s, one
  full-length answer takes over three hours.

The initial result raised two decisions for the owner before the rerun:
1. Whether to apply `+0.5` to the BF16 `dt_bias` (BF16 rounding near the stored
   values must be measured and reported) or to change the harness to upcast it.
   The paper gives no tensor names or dtype.
2. Whether Check 5 runs at this speed, with a faster runtime, or at a smaller
   cap.

### Harness changes after the run

Per the owner on 2026-12-10, Check 1 now expects the stored `BF16` `dt_bias`.
The patcher decodes each value to F32, adds `+0.5`, and rounds back to BF16
(round to nearest, ties to even), so the shard layout is unchanged.
`patch_manifest.json` records the rounding: how many values moved by exactly
`+0.5`, the realized delta range and mean, and the maximum
`|patched - (base + 0.5)|`. The PyTorch worker checks that `dt_bias` loads as
BF16.

`--stop-after-check4` runs Checks 1, 3 and 4 plus one 256-token greedy
base-versus-patched output, then records Check 5 as deferred. It needs no
problem file. Check 5 waits for a faster backend; its caps stay as planned.
Worker stderr goes to a temporary file so log output cannot fill the pipe
and stall a long run. The zero-GPU self-test, Ruff lint and format checks,
and Python compile check passed before the rerun.

### Jupiter BF16 rerun on 2026-12-10

The approved `--backend pytorch --stop-after-check4` run used the existing
`Qwen/Qwen3.5-27B@b7ca741b86de18df552fd2cc952861e04621a4bd` snapshot.
The index SHA-256 was
`b3737e9d00bda0e37f0b873629d98bf9b407bef35735b9193c23d9844bcc96a6`.
The harness from `2cd3b42d4` had SHA-256
`1e713b2abf43ad5a9fcd9868780a13210f3f9711d0e4ce5a7d0892bae5efd3f8`.
It ran on the local Radeon 8060S (`gfx1151`) with Python 3.14.4,
PyTorch `2.11.0+rocm7.13.0a20260426`, and Transformers `5.27.0`.
Hugging Face ran offline, and the launcher verified that IPv4, IPv6, and
packet sockets were blocked for the harness and its workers. The run used
zero downloads and $0 cloud spend. The harness exited 0 after 569.7 s.

| Check | Verified result |
| --- | --- |
| 1. Checkpoint identity and BF16 patch | 11 shards, 1,199 indexed tensors, and 48 BF16 `linear_attn.dt_bias` tensors. Adding `+0.5` in F32 and rounding back to BF16 moved 2,177 of 2,304 scalars by exactly `+0.5`. The realized delta ranged from `0.4921875` to `0.515625` with a mean of `0.5000077618492974` and a maximum rounding error of `0.015625`. |
| 3. State reset | Three orders on 57 scored tokens. Maximum absolute log-probability drift was `0.0` after both the long prefill and the short generation, within `1e-6`. The in-session overlay reset order was skipped because the PyTorch worker lacks that operation. |
| 4. Sequential patched reload | The first patched worker exited before the second started. Maximum absolute logit difference between the two fresh loads was `0.0` at a tolerance of `1e-6`. The maximum absolute shift from the base checkpoint was `2.53125`. |
| Greedy sanity generation | On “What is 17 * 23? Explain briefly.” both arms reached the 256-token cap at temperature zero. The outputs first differed at token 216 (zero-based index 215). |
| 5. Cap-sliced comparison | Deferred to a faster runtime with the planned caps intact. |

An independent byte comparison confirmed that every BF16 value matched
PyTorch's CPU rounding and that the patched shard matched the base shard
byte for byte outside the 48 target ranges. The other ten overlay shards
resolved to the original files.

The artifacts are on Jupiter under
`self-edit-stage2/20261210-bf16-checks134/`.

| File | SHA-256 |
| --- | --- |
| `stage2_receipt.json` | `fdca5af08167162087ddd681b6ef04fcd41cd585a38f3c6a3fb07d029cf76795` |
| `patch_dt_bias_p05/patch_manifest.json` | `5e57974e883c2c69c12989e161d84558cfe80337f29a1d864748054d78be2bd6` |

The same directory contains `run.log` and `launch.sh`.

## Jupiter runtime qualification on 2026-12-10

On the existing patched BF16 checkpoint, a four-cell replay held the first 34
generated tokens fixed and varied PyTorch compilation and cache type. Eager
dynamic and eager static cache produced identical logits at token 35. Both
compiled paths lowered token 14377 from 28.25 to 28.125, a single BF16 unit in
the last place, tying token 2542. Strict greedy selection chose 2542 in the
compiled cells. A post hoc Doe comparison with a 0.125 near-tie margin selected
2542 in all four cells. The replay used one diagnostic position and forced
compilation for the dynamic-cache cell.

On the same Jupiter GPU, llama.cpp `d3178706c44cca43ac5f4c37b60715f9aa254938`
converted the existing patched shards locally to text-only BF16 GGUF and ran
with Vulkan. It reserved 131,328 unified cache cells across four sequences.
The short four-sequence replay used FP16 KV and stripped PyTorch's left padding.
All four rows matched PyTorch eager's greedy choice at token 35. On the
previously divergent row, logits for tokens 14377 and 2542 were 28.22861 and
28.16442. The maximum absolute difference across all rows and the full
vocabulary was 0.24968. This comparison covers one position per row.

| Short decode measurement | Tokens/s |
| --- | ---: |
| llama.cpp Vulkan, one sequence for 32 synthetic tokens | 4.35 |
| PyTorch compiled ROCm, four sequences for 256 tokens | 11.57 |
| llama.cpp Vulkan, four sequences for 128 tokens | 15.19 |

Vulkan's four-sequence rate was 31% higher. Applying it to the 2,064,384-token
maximum in the planned Check 5 gives 37.7 hours if every answer reaches its cap
and the short-context throughput holds. That projection excludes prefill, model
loading and any loss of batch utilization. Long-context throughput, greedy
cap-equivalence and paired correctness are pending. There were zero model
downloads and $0 cloud spend.

In the private run folders, `self-edit-token35-replay-20261210/` holds the
PyTorch replay and Doe selector receipts. The Vulkan replay scripts, fixed token
IDs, logits, runtime logs and summary are under
`self-edit-stage2-qualification/`. On Jupiter the build,
local GGUF and logs are at `self-edit-vulkan.UoW82k/`.

| File | SHA-256 |
| --- | --- |
| `vulkan-qualification.json` | `3e6a77e57162227d2b9269de3e6f6eca17f61a45b8b774b8a4f4711426ac74ce` |
| `patched-bf16.gguf` | `97df9eb14a680ab1d933d558480c401a628c6413e1e6c5aadf4b60e74587bcb3` |

Doppler `5c897c1e8` exposes advanced logits methods on its raw-access model
session. Qualifying it for this run still requires a Qwen3.5-27B conversion spec
and a parity check on the converted checkpoint. See the [Doppler audit](../README.md#doppler-gap-verified-against-doppler-5c897c1e8-2026-12-10).
