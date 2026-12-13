# Six-Bit v3 Prospective Certified-Solving Protocol (`PROTOCOL-V3`)

**Date:** 2026-12-13  
**Status:** Frozen prior to holdout package download and benchmark execution.  
**Lane:** Shared Dictionary Capacity under W2 (`W2_cap160` and `W2_uncapped`).

## 1. Objective & Referee Requirements Addressed

This protocol directly tests the Rung 3 promotion condition identified in the independent referee review of *Proving a Shared Dictionary Is Too Small*:

1. **Unseen, rank-inconclusive instances:** Fresh repositories disjoint from all prior Six-Bit v1/v2 suites (including `three.js`, `serde`, `pino`, `TB`, `DEV`, and `AGREE`), selected deterministically by SHA-256 prior to download, with every scored budget satisfying `rank <= K < alphabet` (so ordinary forced-block rank solves **0** questions).
2. **Capped and uncapped separated:** Every `(corpus, budget)` pair is scored independently under `W2_cap160` (160 UTF-8 byte cap) and `W2_uncapped` (no length cap).
3. **Formal/external verification parity across every certified arm:**
   - **`sixbit-v3-lean`**: `sixbit_v3_solver.py` (`Peel-DAG` + verified Fractional LP Duals + Subspace-Guided Primal). Every `"no"` answer is compiled to `.sbw` and machine-checked from raw `QUESTION.json` by **`sixbit-lean-check`**, a native binary extracted from `SixBitLean.verifyCert_sound` proved in pure Lean 4 core (zero `sorry`, zero external libraries, axioms restricted to `[propext, Classical.choice, Quot.sound]`). Every `"yes"` answer is checked by `check_sixbit.check_dictionary`.
   - **`roundingsat`**: Blind OPB encoding (`projects/sixbit-blind-encodings`) + RoundingSat `d4edbf7` (`opt`, v2 pilot winner) + **VeriPB 3.0.2** for `"no"` (`s VERIFIED UNSATISFIABLE` or `s VERIFIED BOUNDS INF <= obj <= INF`) and `check_sixbit.check_dictionary` for `"yes"`.
   - **`cgss`**: Blind WCNF encoding + certified CGSS `7b49f63` (`wce`, v2 pilot winner) + **VeriPB 2.3.0** (`--wcnf`, verified lower bound `> K`) for `"no"` and `check_sixbit.check_dictionary` for `"yes"`.
   - **`roundingsat-nolog`** (proof-free control): Same as `roundingsat` with `--no-proof`; `"no"` claims are logged for comparison only and NEVER counted as certified.
4. **Equal end-to-end resource limits with higher memory ceiling:**
   - Executed on Jupiter (`x86_64`, 32 cores, 122 GiB RAM) via `systemd-run --user --scope` cgroup v2 (`MemorySwapMax=0`) + `taskset -c <core>` + `timeout -s KILL`.
   - **Memory limit:** **40 GiB resident RAM (`40960M`)** per job (2.5x higher than v2's 16 GiB cap, eliminating 16 GiB OOM artifacts; at most 2 concurrent jobs within 88+ GiB available RAM).
   - **Wall-clock limit:** **300.0 s** per solve and **300.0 s** per check.
   - **Primary strict end-to-end acceptance:** an answer counts as **end-to-end certified** iff verified (`accepted == true`) AND **`solve_wall_s + check_wall_s <= 300.0 s`** (charging preprocessing, encoding, solving, witness compilation, and formal/external proof checking inside ONE shared 300.0 s budget). Split-clock acceptance (`solve_wall_s <= 300 s`, `check_wall_s <= 300 s`) is also reported for comparison with v2.
5. **Memory-sensitivity control (reported separately, excluded from primary unseen score):**
   - Re-run the 4 v2 `pino` holdout questions where `roundingsat` suffered 16 GiB OOM in v2 (`H03.W2_cap160.64`, `H03.W2_cap160.65`, `H03.W2_cap160.66`, `H04.W2_cap160.69` or all 4 exact v2 OOM holdout tags) under the 40 GiB limit to measure exact memory-ceiling sensitivity.

## 2. Deterministic Unseen Corpus Selection (Frozen Before Download)

- **Candidate pool (16 npm packages, disjoint from all prior suites):**
  `zod, ajv, acorn, marked, luxon, dayjs, yaml, postcss, handlebars, nunjucks, cheerio, semver, immer, fastify, kysely, remeda`
- **Selection seed (`v3.1` amendment prior to any solver execution, after v3.0 found only 2/4 packages shipping non-`dist` source):**
  `SEED_TEXT = "sixbit-v3.1-rung3-prospective-2026-12-13:" + ",".join(POOL_V3)`
- **Package ordering:** Sort `POOL_V3` by `SHA-256(SEED_TEXT + ":" + pkg)` ascending. Fetch packages strictly in this order (`latest` dist-tag from `https://registry.npmjs.org/<pkg>`, verifying npm `sha512` tarball integrity) until **4 distinct packages** each yield **3 file-disjoint valid groups** (`12` total corpora `V01..V12`).
- **Purely structural group extraction (ZERO solver/prover runs during selection):**
  - Include UTF-8 source files ending in `.ts`, `.js`, `.mjs`, `.cjs` (excluding `.d.ts`, `.min.js`, dot-paths, `node_modules`, `vendor`, `test`, `tests`, `__tests__`, and minified files with any single line `> 500` chars), size `400..14,000` bytes, with SHA-256 absent from all prior Six-Bit v1/v2 suites (including `pino`).
  - Within each directory, slide windows of `4, 5, 6, 3` distinct files with `2,000 <= total_bytes <= 14,000`.
  - Structural filter: `nullity d = |alphabet| - rank >= 3` and `max_forced_block_len >= 120` characters.
  - Order candidates by `SHA-256("".join(file_hashes))` ascending; greedily pick the first **3 file-disjoint groups** per package.
- **Budgets:** For each corpus `V01..V12`, take `{r, r + 1, r + 2}` restricted to `1 <= K < alphabet`, evaluated under BOTH `W2_cap160` and `W2_uncapped` (`72` rank-inconclusive unseen questions: `36` capped + `36` uncapped).

## 3. Pre-Registered Promotion Criteria (Rung 3)

All claims are evaluated on the primary unseen suite (`V01..V12`, `K >= r` on 100% of questions) under the strict **end-to-end 300.0 s / 40 GiB / 1-core** contract:

- **G1 (Zero contradictions):** Zero disagreements between any two certified answers across all arms (`yes` vs `no`).
- **G2 (Certified impossibility advantage — Rung 3 core gate):** `sixbit-v3-lean` (Lean 4 formally verified) certifies **strictly more infeasible (`"no"`) questions** on `V01..V12` than BOTH `roundingsat` (VeriPB 3.0.2) AND `cgss` (VeriPB 2.3.0), with capped (`W2_cap160`) and uncapped (`W2_uncapped`) counts reported separately.
- **G3 (Total certified coverage):** `sixbit-v3-lean` certifies **strictly more total questions** (`"yes"` + formally verified `"no"`) on `V01..V12` than BOTH `roundingsat` and `cgss`.
