# Selective Access v3 (`SR03`) Pre-Registered Freeze & Predictive Reuse-Law Protocol

**Freeze rule:** `PROTOCOL-V3.md`, `writer.py`, `reader.py`, `predict.py`, `audit.py`,
`run_v3.py`, `test_v3.py`, and `SHA256SUMS-FREEZE` are hashed, committed, and pushed to
`origin/main` **BEFORE** downloading any untouched Rust (`tokio`) or Go
(`github.com/prometheus/client_golang`) holdout archive or evaluating any metric on them.

**Historical record preservation:** The original `SR02` `three.js` `H3` miss (`-2,631 B`
unconditional `later_k2` net sum on `sr02-core-local` vs plain `zstd-256`, because `71.7%`
of disjoint `three.js` pairs touched `<= 5` blocks; `projects/selective-access-v2/README.md`)
remains permanently unmodified and explicitly cited in `SR03` reporting.

## 1. Zero-Parameter Analytical Occupancy Law (`predict.py`)
Rather than fitting a per-language cutoff or picking long sessions expected to win,
`ZeroParamPredictor` (`predict.py`) predicts absolute fetched bytes and net savings
**strictly from build-time archive statistics and directory block geometry before executing
any workload reads**, with **zero fitted parameters**:

For any archive on a file group with directory length `dir_bytes` and total uncompressed
bytes `R = sum_f L_f`:
- `r_arm = total_payload_bytes / R` (build-time compressed payload per raw byte).
- `D_arm = core_size` for `trained-D` zstd (`0` for plain `zstd`).
- For Codec 6 (`sr02-core`, `sr02-core-local`) and Codec 7 (`sr02-flat`):
  - `gamma_hdr = 6 + 2 * n_bands` (exact shared header + canonical Huffman band table).
  - `q_u`: exact fraction of `256`-byte blocks that touch shared bank byte `u` (`1.0` in `dense` mode).
  - `q_{f,v}`: exact fraction of file `f`'s blocks that touch local bank byte `v` (`1.0` in `dense` mode).

For any read session `S = [(f_1, s_1, e_1), ..., (f_k, s_k, e_k)]` over `k` distinct files
(`n_runs = len(S)` contiguous slices), using only file lengths `L_f` from the archive directory:
- `B_M(S)`: number of distinct `M`-byte blocks touched by `S`.
- `U_M(S)`: exact uncompressed bytes covered by those touched `M`-byte blocks.
- Baseline expected bytes (`plain zstd` or `trained-D` at block size `M`):
  `E[Base_M(S)] = dir_bytes + D_base + r_base * U_M(S) + 4 * (B_M(S) + n_runs)`
- SR03 expected bytes (`block = 256`, `ranges` or `dense` mode):
  `E[Shared(B_256)]   = gamma_hdr + sum_u (1 - (1 - q_u)^B_256)`
  `E[Local(B_256, k)] = k * mean_f ( 4 * 1_{|L_f|>0} + sum_v (1 - (1 - q_{f,v})^(B_256 / k)) )`
  `E[SR(S)]           = dir_bytes + r_sr * U_256(S) + 4 * (B_256(S) + n_runs) + E[Shared] + E[Local]`
- Predicted net savings (`> 0` predicts SR03 saves bytes over `Base_M`):
  `E[Delta(S)] = E[Base_M(S)] - E[SR(S)]`
- Predicted best plain `zstd` block size for a workload `W`:
  `M*(W) = argmin_{M in {256,512,1024,2048,4096,8192}} mean_{S in W} E[zstd_M(S)]`.

## 2. Arms, Ablations, and Four Operational Metrics
Every archive uses identical `SR03` framing and byte accounting:
- **Composed shared-only (`sr02-core`, Codec 6):** `160` shared rules, `0` local rules, tiered canonical Huffman + cost-aware intra-block token-LZ, evaluated in both demand-paged `ranges` and `dense` modes.
- **Composed shared+local (`sr02-core-local`, Codec 6):** `144` shared rules, `16` pruned local rules (`min_freq = 8`), tiered canonical Huffman + token-LZ, in both `ranges` and `dense` modes.
- **Flat-dictionary ablation (`sr02-flat`, Codec 7):** `160` flat literal global entries (`u16` offset table + literal pool, `0` local rules) with the **exact same tiered canonical Huffman + cost-aware intra-block token-LZ**, in both `ranges` and `dense` modes.
- **Tuned `zstd -19` baselines across block sizes:** plain `zstd` at `256, 512, 1024, 2048, 4096, 8192` B blocks; `trained-256` and `trained-1024` at `256` B; `trained-1024` at `8192` B (storage floor).
- **Reference controls:** `SR01 core` (`256` B fixed-width) and `direct` (raw byte-range, block `0`).

Four operational axes measured on every arm:
1. **Archive storage** (`stored` bytes).
2. **Bytes fetched** across **11 workloads per language**, explicitly including short sessions:
   - `64B` at `k = 1, 2, 3, 5, 10`
   - `diff` (first hunk) at `k = 1, 2, 3, 5, 10`
   - `later_k2` (all disjoint second-hunk `k = 2` pairs)
3. **Range requests** (audited by `audit.py`): `raw_range_ops`, exact contiguous coalesced intervals (`coalesced_gap0`), and 64-byte-line coalesced intervals (`coalesced_gap64`).
4. **Decode wall time**: median warmed microseconds per session and per read (`time.perf_counter_ns()`, `5` repeats after warmup, pure-Python `SR03` vs C `libzstd` reported without adjustment).

## 3. Untouched Rust and Go Holdout Corpora
Zero files or releases downloaded or inspected prior to freeze commit:
- **Rust (`tokio`):** `https://static.crates.io/crates/tokio/tokio-{ver}.crate`, `src/**/*.rs`, primary release pair `1.42.0 -> 1.43.0` (deterministic fallbacks `1.40.0 -> 1.43.0`, `1.38.0 -> 1.43.0`, `1.38.0 -> 1.42.0` only if `< 24` qualifying changed UTF-8 files of `512..8192` B exist). Two disjoint 12-file groups (`rust_g1`, `rust_g2` = `24` files), ordered strictly by ascending SHA-256 of relative path.
- **Go (`github.com/prometheus/client_golang`):** `https://proxy.golang.org/github.com/prometheus/client_golang/@v/{ver}.zip`, `**/*.go`, primary release pair `v1.20.5 -> v1.21.0` (deterministic fallbacks `v1.19.1 -> v1.21.0`, `v1.19.1 -> v1.20.5`, `v1.18.0 -> v1.20.5` only if `< 24` qualifying files exist). Two disjoint 12-file groups (`go_g1`, `go_g2` = `24` files), ordered strictly by ascending SHA-256 of relative path.

## 4. Pre-Registered Rung 4 Gates (Evaluated on `holdout_rust_go` Only)
- **P1 (Independent audit):** From-scratch `audit.py` passes with `0` errors across `100%` of archive SHA-256s, dense byte accounting, Codec 7 flat-pool closure, whole-file reconstructions, audited multi-read ledgers (bytes + `raw_range_ops` + `coalesced_gap0` + `coalesced_gap64`), and disjoint `later_k2` reads.
- **P2 (Prospective zero-parameter prediction of when reuse pays across 22 unseen Rust + Go workloads):**
  For **both** `sr02-core` and `sr02-core-local` (in `ranges` mode), evaluated against **both** `zstd-256` and oracle-best tuned `zstd(M*)`:
  - **P2a:** `>= 19/22` (`>= 86.4%`) exact workload-level net-savings sign predictions (`E[Delta] > 0` matches `actual_Delta > 0`).
  - **P2b:** Workload-mean net-savings RMSE `<= 45.0 B` across all `22` workloads.
  - **P2c:** Pooled per-session sign accuracy `>= 85.0%` across all individual sessions (`k = 1, 2, 3, 5, 10` and `later_k2`).
  - **P2d:** Exact corpus-level `later_k2` net-savings sign match on both Rust and Go whenever `|actual_mean_delta| >= 15.0 B` (exact predicted vs actual mean/net reported verbatim regardless).
  - **P2e:** Exact selection of oracle-best plain `zstd(M*)` block size on `>= 18/22` workloads before executing reads.
- **P3 (4-axis reporting & ablations):** Full reporting of storage, bytes, range requests (`ranges` vs `dense`), decode latency (Python vs C `libzstd`), `sr02-flat` ablation, tuned `zstd` block sweep, and explicit preservation of the `three.js` `H3` miss.
