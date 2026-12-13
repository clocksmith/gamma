# Six-Bit v3.2 Git-Frozen Prospective Confirmation Protocol (`PROTOCOL-V3.2`)

**Freeze discipline:** This protocol, `build_holdout_v3_2.py`, `solver/sixbit_v3_solver.py`,
all Lean 4 checker sources under `lean_checker/` (with `AXIOMS-VERIFIED.txt`), and
`benchmark/check_sixbit_v3_lean.py` are hashed in `SHA256SUMS-V3.2-FREEZE` and committed
to git **BEFORE** any package in `POOL_V3_2` is fetched from npm.

## 1. Fresh Disjoint Package Pool & Corpus Selection
- **Pool (20 large multi-file npm packages, 100% disjoint from v1, v2, v3.1, and prior aborted pool drafts that exited before writing any questions):**
  `mathjs, underscore, async, highlight.js, katex, moment, webpack, eslint, sinon, mocha, leaflet, prismjs, terser, chart.js, gl-matrix, chroma-js, simple-statistics, escodegen, chai, bluebird`.
- **Deterministic order:** SHA-256 of `"sixbit-v3.2-git-frozen-prospective-v3-2026-12-13:" + ",".join(POOL_V3_2) + ":" + pkg`.
- **Selection:** Take the first 4 packages yielding at least 2 disjoint rank-inconclusive groups using the exact v3.1 structural filter (`3–6` files, `2–14 KB`, `nullity >= 3`, `max_block_len >= 120`, sliding windows ordered by SHA-256 of joined file hashes, zero SHA-256 overlap with all prior corpora).
- **Questions:** `4 packages x 2 groups x 2 rules (W2_cap160, W2_uncapped) x 3 budgets (rank, rank+1, rank+2) = 48` unseen rank-inconclusive questions.
- **Direct on-disk raw-file verification:** Every extracted npm file is persisted verbatim to `<raw_dir>/<group>/file_<i>.src` with pinned SHA-256; `check_sixbit_v3_lean.py` passes those on-disk paths directly to `sixbit-lean-check --raw` (`"no"`) and `--yes-raw` (`"yes"`) without extracting source texts from JSON.

## 2. Shared Budget & Primary Metric
- **Shared limits:** `40 GiB` cgroup v2 resident memory (`MemorySwapMax=0`), `1` pinned CPU core, `300 s` end-to-end wall limit (`solve + compile + verify <= 300 s`).
- **Primary metric (one number first per arm):** **Verified decisions within budget** (`e2e_accepted`), reported overall, separated by rule (`W2_cap160` and `W2_uncapped`), and aggregated both at the question level (`48` questions) and at the independent corpus-group level (`8` groups).
- **Arms:** `sixbit-v3-lean` (Lean 4 `--raw`/`--yes-raw` on direct on-disk npm files), `roundingsat` (`opt` + VeriPB 3.0.2), and `roundingsat-dec` (`dec`, pure decision `sum x <= K` + VeriPB 3.0.2).

## 3. Pre-Registered Acceptance Gates
- **G1:** `0` contradictions across all arms and independent Lean 4 `--yes-raw` recheck of all `"yes"` witnesses.
- **G2:** `sixbit-v3-lean` achieves strictly more verified `"no"` decisions within `300 s` e2e than both `roundingsat` (`opt`) and `roundingsat-dec` (`dec`), and strictly more total verified decisions within `300 s` e2e, with `0` OOM kills on baseline arms.
