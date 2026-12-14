# Selective Access v4 (`SR04`) Prospective Protocol

**Freeze rule:** This protocol, all `SR04` code (`writer.py`, `reader.py`, `sr04_decode.c`, `trace.py`, `predict.py`, `audit.py`, `run_v4.py`, `test_v4.py`), and the `dev`-fitted lookup baseline (`receipts/dev/dev_lookup_models.json`) MUST be hashed into `SHA256SUMS-FREEZE` and committed to git **before** cloning, inspecting, or evaluating any unseen holdout repository below.

## 1. Scientific Questions & Guardrails

`SR04` directly closes all four methodological gaps identified in the `SR03` audit:

1. **Dense is the primary candidate, NOT the presumed winner:** `sr04-core-dense` (Codec 6, single-fetch shared BPE-DAG bank, 3 serial dependency rounds) is evaluated head-to-head against plain `zstd -19` (`256..8192` B), trained-dictionary `zstd -19` (`trained-256`, `trained-512-d256`, `trained-512`, `trained-256-d1024`, `trained-1024`), per-file local-only dictionaries (`sr04-local-only-dense`, Codec 9), and raw contiguous reads (`direct`, Codec 5) across real git commit review sessions where short `k = 1` visits and cold starts remain intact. Demand-paged `ranges` arms (`sr04-core-ranges`, `sr04-flat-iso-ranges`) are retained strictly as secondary diagnostics.
2. **Pure layout isolation (zero vocabulary confound):** `encode_isolated_pair` trains ONE `SharedPlan` (identical common byte leaves, identical BPE rules, identical tiered canonical Huffman band table, identical local extensions, and **bit-for-bit identical compressed chunk payloads**) and serializes it as both Codec 6 (`sr04-core-dense`, 2-byte DAG child pairs) and Codec 8 (`sr04-flat-iso-dense`, 16-bit offset table + expanded literal pool). Any delta in archive size, transferred bytes, request count, or compiled C decode latency isolates DAG composition layout alone.
3. **Symmetric gap-charged transport accounting:** Under any coalescing policy `gap in {0, 64, 256}` B and per-request framing overhead `req_overhead in {0, 64, 256}` B, every arm — **including every `zstd`, `trained-zstd`, `direct`, and `SR04` arm** — passes through the exact same deduplicated interval coalescer:
   - `logical_bytes = sum(hi - lo for exact deduplicated intervals)`
   - `wire_bytes(gap) = sum(hi - lo for intervals merged when next_lo - cur_hi <= gap)`
   - `gap_bytes(gap) = wire_bytes(gap) - logical_bytes >= 0`
   - `effective_bytes(gap, req_overhead) = wire_bytes(gap) + req_overhead * requests(gap)`
   - `serial_rounds`: sequential round trips forced by data dependencies (`2` for `direct`, `3` for `zstd`/`trained`/`SR04-dense`/`SR04-local-only`, `3 + max_chase_depth` for `SR04-ranges`).
4. **Compiled C11 decoder against native C `libzstd` (cold starts intact):** `sr04_decode.c` (`clang -O3 -std=c11`, linked against native `libzstd`) benchmarks every session from a cold archive open (`sr04_session_open -> parse dir -> load shared/local bank or ZSTD_createDDict -> decode all hunks -> sr04_session_close`) using batched sub-microsecond `CLOCK_MONOTONIC_RAW` timing (`7` repeats x `32` full cold iterations per session), reporting across-session median (`p50`), `p95`, `p99`, and mean latency alongside comparable-archive-size (`<= 1.05x` storage of `sr04-core-dense`) and unconstrained `zstd` baselines.
5. **Rung 4 pre-session format selection scored on actual operational decision cost:** Before reading any payload byte of an unseen session `S_t`, `ZeroParamSelector` uses only the archive directory, archive length, and build-time C self-calibration (`ArchiveProfileV4`) to pick a format from:
   - **Primary menu (`compressed_menu`, 11 compressed formats, excluding uncompressed `direct`):** `zstd-256`, `zstd-512`, `zstd-1024`, `zstd-2048`, `trained-256`, `trained-512-d256`, `trained-512`, `trained-1024`, `sr04-local-only-dense`, `sr04-core-dense`, `sr04-core-local-dense`.
   - **Minimal dual-format menu (`two_arm_menu`):** `["sr04-core-dense", dev_best_zstd]`.
   - **Unconstrained diagnostic menu (`full_menu_with_direct`):** `compressed_menu + ["direct"]`.
   Every choice is scored on **actual measured cost** (`wire_bytes_g64`, `effective_bytes_dc`, `effective_bytes_wan`, `e2e_dc_us`, `e2e_wan_us`) against: (a) `Always-Dense` (`sr04-core-dense`), (b) `Always-Tuned-Zstd` (both dev-selected AND unseen-oracle single best `zstd`), (c) `DevLookupSelector` (2D `(k_bucket, raw_bytes_bucket)` and 1D `k_bucket` tables fitted ONLY on `dev`), and (d) `Per-Session Oracle`.

## 2. Serving Profiles (Pre-Registered)

All transport & serving profiles are applied identically to every arm:
- **`local_g64`:** `gap = 64 B`, `req_overhead = 0 B` (pure gap-charged wire bytes `wire_bytes_g64` + pure C cold latency `cold_us`).
- **`dc_g64_o64`:** `gap = 64 B`, `req_overhead = 64 B`, `rtt_us = 200 us/round`, `req_us = 25 us/req`, `bw_mbps = 1000 Mbps` (`effective_bytes_dc` and `e2e_dc_us`).
- **`wan_g256_o256`:** `gap = 256 B`, `req_overhead = 256 B`, `rtt_us = 10000 us/round`, `req_us = 100 us/req`, `bw_mbps = 100 Mbps` (`effective_bytes_wan` and `e2e_wan_us`).

## 3. Corpora & Real Commit Trace Extraction (`trace.py`)

For each repository, `trace.py` shallow-clones (`--bare --single-branch --depth=360`) the pinned tag, scans up to `350` non-merge single-parent commits backwards from `ref`, filters to valid UTF-8 files (`512 <= size <= 16384 B` at `ref`) matching the repo's pre-registered extension/prefix rules, grows a contiguous archive set up to `48` files without splitting commits, and retains **every intact commit** (up to `150` sessions) whose qualifying modified files lie within the archive set — preserving short `k = 1` fixes, medium `k = 2..4` changes, and multi-file `k >= 5` reviews verbatim.

- **Dev suite (used BEFORE freeze to validate code and fit `DevLookupSelector`):**
  1. `py_pytest`: `https://github.com/pytest-dev/pytest.git` (`8.4.0`, `src/_pytest/**/*.py`) — `30` files, `50` sessions (`41` `k=1`, `9` `k>=2`).
  2. `py_sphinx`: `https://github.com/sphinx-doc/sphinx.git` (`v8.0.2`, `sphinx/**/*.py`) — `48` files, `101` sessions (`82` `k=1`, `19` `k>=2`).

- **Strictly untouched prospective holdout suite (4 fresh languages, NEVER cloned or inspected prior to freeze commit):**
  1. **TypeScript (`ts_hono`):** `https://github.com/honojs/hono.git`, refs `["v4.6.0", "v4.5.0", "v4.4.0"]`, `src/**/*.ts` (excluding `.test.` / `.spec.`).
  2. **Rust (`rs_ripgrep`):** `https://github.com/BurntSushi/ripgrep.git`, refs `["14.1.1", "14.1.0", "14.0.3"]`, `crates/**/*.rs` (fallback if `< 25` intact sessions: `sharkdp/bat` `v0.24.0`, `src/**/*.rs`).
  3. **Go (`go_fzf`):** `https://github.com/junegunn/fzf.git`, refs `["v0.56.0", "v0.55.0", "v0.54.0"]`, `src/**/*.go` (excluding `_test.go`; fallback if `< 25` intact sessions: `spf13/cobra` `v1.8.1`).
  4. **C (`c_curl`):** `https://github.com/curl/curl.git`, refs `["curl-8_11_0", "curl-8_10_1"]`, `lib/**/*.c`.

## 4. Pre-Registered Acceptance Gates (Falsifiable)

- **G1 — Independent Audit, Isolation & C Parity (Mandatory for all claims):**
  - `audit.py` reports `0` errors across 100% of archives (full-archive coverage), 100% of sessions (symmetric gap-charged transport at `gap = 0, 64, 256` for all arms including `zstd`), 100% of `sr04_bench verify` compiled C == Python == raw SHA-256 checks, and 100% bit-identical chunk payloads (`chunks_sha256_match == True`) for Codec 6 vs Codec 8 on every repo.
- **G2 — Pure Composition Layout Isolation (Rung 3 mechanism gate):**
  - On every unseen holdout repository, with bit-identical chunk payloads, `sr04-core-dense` (Codec 6) must strictly reduce BOTH archive storage and mean gap-charged session bytes (`wire_bytes_g64`, `effective_bytes_dc`) relative to `sr04-flat-iso-dense` (Codec 8), while disclosing the exact compiled C cold `p50`/`p95` decode-time delta honestly.
- **G3 — Operational Head-to-Head at Comparable Archive Size (Rung 3 operational gate):**
  - Report `sr04-core-dense` honestly against BOTH (a) best storage-matched `zstd` (`archive_bytes <= 1.05x sr04-core-dense`) AND (b) unconstrained overall-best `zstd` on all 4 unseen holdout repos, stratified into `all`, `k = 1`, and `k >= 2`, reporting `wire_bytes_g64`, `gap_bytes_g64`, `requests_g64`, `effective_bytes_dc`, and compiled C cold `p50`/`p95`/`p99` latency.
  - Passes operational Rung 3 on storage-matched selective access if `sr04-core-dense` beats storage-matched `zstd` on BOTH mean `effective_bytes_dc` AND compiled C cold `p50` latency on at least `3/4` unseen holdout repositories (while reporting honestly whenever unconstrained smaller-block `zstd` beats `sr04-core-dense` on `k = 1`-heavy streams).
- **G4 — Pre-Session Format Selection Decision Cost (Rung 4 gate):**
  - Evaluated on the primary **`compressed_menu`** across the 4 untouched holdout repositories (each session chosen BEFORE reading any payload byte):
    1. **Pooled traffic win:** On BOTH `wire_bytes_g64` AND `effective_bytes_dc`, `ZeroParamSelector` achieves **strictly lower actual total transferred bytes** than ALL THREE baselines simultaneously — `Always-Dense`, `Always-Oracle-Best-Zstd`, AND `DevLookupSelector (2D)` — with `>= 3.0%` actual byte savings over the better of `Always-Dense` and `Always-Oracle-Best-Zstd`, and `>= 80%` capture of oracle-achievable gain.
    2. **Cross-language consistency:** Beats ALL THREE baselines simultaneously on `effective_bytes_dc` on at least **`3/4`** unseen holdout repositories individually.
    3. **Secondary dual-format & time checks (reported honestly alongside G4):** Report whether `two_arm_menu` (`sr04-core-dense` vs `dev_best_zstd`) and latency objectives (`e2e_dc_us`, `e2e_wan_us`) also beat all three baselines; note explicitly that per-session switching across formats requires multi-format storage or build-time format selection for matching session mixes.
  - If G4 fails on either traffic metric or cross-language consistency, **Rung 4 MUST be withheld**.
