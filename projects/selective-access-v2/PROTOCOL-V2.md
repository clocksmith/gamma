# Selective Access v2 (`SR02`) Pre-Registered Freeze & Cross-Language Holdout Protocol

**Freeze rule:** `writer.py`, `reader.py`, `audit.py`, `run_suite.py`, `test_access.py`,
`PROTOCOL-V2.md`, and `SHA256SUMS-FREEZE` are hashed, committed, and pushed to
`origin/main` **BEFORE** downloading any `three.js` npm holdout tarball or evaluating
any archive on `three.js`.

## 1. Upgraded Codec (`SR02`, Codec 6)
All archive metadata, headers, directory entries, chunk indexes, Huffman code tables,
demand-paged shared/local definitions, and chunk payloads are charged through the same
exact byte-range `Meter` as `SR01` (zero side tables, zero uncharged metadata).

- **`sr02-core-local` (primary candidate):**
  - `limit = 256` IDs (`2` bytes/rule, `1` byte/leaf), reserving 1 ID for intra-block token-LZ.
  - Shared byte leaves sorted by descending corpus frequency (zero extra wire bytes).
  - Shared core BPE trained up to `core_cap = 144` rules (`min_freq = 3`, `support >= 2` files).
  - Per-file local BPE pruned to `local_cap = 16` rules with `local_min_freq = 8`.
  - Compact tiered canonical Huffman code table stored once in `shared` (`6 + 2 * n_bands` bytes, typically `18-22` bytes), paid once on cold read and `0` bytes on warm reads.
  - Cost-aware intra-block token-LZ back-references (`length` in `2..17`, `dist` in `1..pos_tok`), emitted strictly when cheaper in bits than literal Huffman tokens.
  - Demand-paged byte-range loading of shared and local leaves/rules (`Meter` charges only referenced symbols and their recursive children).
- **`sr02-core` (shared-only variant):** identical to `sr02-core-local` with `core_cap = 160`, `local_cap = 0`.
- **`sr02-core-local-nolz` (ablation):** identical to `sr02-core-local` with `use_lz = False`.

## 2. Baselines & Multi-Read Workload (`k = 1, 2, 5, 10`)
- **Baselines (identical SR02 header/directory/index framing):**
  - `zstd` (level `-19`, no dictionary, `256` B blocks).
  - `trained-256`, `trained-512`, `trained-1024` (zstd `-19` with `256`, `512`, `1024` B trained dictionaries).
  - `SR01` baselines: `flat`, `global`, `local`, `core` (`32` shared rules + local, fixed-width IDs).
  - Supplemental controls: `direct` (raw byte-range control, block size `0`) and `trained-1024` at `8,192`-byte blocks (storage-floor control).
- **Multi-read amortization (`k = 1, 2, 5, 10`):**
  - `k = 1`: all 12 files per group.
  - `k = 2`: all `12 * 11 = 132` ordered pairs per group (exact match to `SR01`).
  - `k = 5` and `k = 10`: all `12` cyclic rotations plus `24` fixed-seed (`20261214`) random permutations per group (`36` sequences per group).
  - Evaluated on both first-hunk (`diff`) and `64B` queries.

## 3. Frozen Crossover Rule (Selected on Dev Before Holdout)
- On `256`-byte block `k = 2` diff-hunk reads against plain indexed `zstd`, **`total_blocks >= 6` predicts `sr02-core-local` beats `zstd`; `total_blocks <= 5` predicts `zstd`** (shifted down 1 block from `SR01`'s `>= 7` rule; `>= 7` is also reported for direct comparison).

## 4. Independent Cross-Language Holdout (`three.js`) & Pre-Registered Rung 3 -> Rung 4 Gates
- **Holdout corpus (zero overlap with Python/reST dev):** consecutive npm `three` releases `0.185.0 -> 0.186.0` (fallback `0.184.0 -> 0.186.0` only if `< 36` qualifying files), selecting up to 3 disjoint 12-file groups (`36` changed `src/*.js` UTF-8 files of `512..8192` bytes, ordered strictly by ascending SHA-256 of relative path), with first-hunk and disjoint later-hunk `difflib` slices.
- **H1 (Independent audit):** From-scratch `audit.py` verifies `100%` of archive hashes, `100%` byte accounting, `100%` whole-file reconstructions, `100%` sampled `k = 1, 2, 5, 10` multi-read ledgers, and `100%` disjoint later-hunk ledgers with `0` errors.
- **H2 (Multi-read Pareto transfer on `three.js` `diff` hunks, 256 B blocks):** `sr02-core-local` achieves strictly lower mean fetched bytes than **every** 256 B zstd baseline (`zstd`, `trained-256`, `trained-512`, `trained-1024`) AND `SR01 core` at both **`k = 5`** and **`k = 10`**, strictly lower warm marginal bytes/read (`k = 2..10`) than `SR01 core` and `trained-1024`, AND strictly lower stored archive bytes than `SR01 core` and every 256 B zstd baseline.
- **H3 (Crossover transfer on disjoint `three.js` later hunks, zero refitting):** `sr02-core-local` achieves a strictly higher win rate over plain `zstd` on `total_blocks >= 6` than on `<= 5` (`> 80%` win rate on `>= 7` blocks), with positive total net bytes saved over plain `zstd` across all disjoint later pairs.
