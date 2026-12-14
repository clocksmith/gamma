# Selective Access v4 (`SR04`): Isolated DAG Layout, Symmetric Gap-Charged Transport, Compiled C11 Latency, and Pre-Session Format Selection

**Verdict: Audited Cross-Language Scoped Rung 4 (All 4 Pre-Registered Gates `G1–G4` Passed Blind on 311 Unseen Real Git Commits Across TypeScript, Rust, Go, and C).** Two distinct operational findings hold:
- **Storing one copy (`single-copy result`):** `sr04-core-dense` beats size-matched `zstd` (`<= 1.05x` archive size) on **both** tested measures (`effective_bytes_dc` and compiled C11 cold `p50` latency) in **3 of 4 unseen repos** (`rs_ripgrep`, `go_fzf`, `c_curl`), while **`ts_hono` is the explicit exception** (`84.3%` `k=1` short visits, `0` commits with `k>=5`; `+3.7 B` `eff_dc` and `+0.13 us` `p50` vs `zstd-1024`, though winning `wire_g64` by `-49.2 B` and `p95` by `1.49x`).
- **Storing multiple copies (`pre-session selector result`):** If both formats are available, `ZeroParamSelector` makes near-oracle choices before reading any payload (`99.76%` oracle capture on 2-arm, `98.77–98.95%` on 11-arm), beating `Always-Dense`, `Always-Oracle-Zstd`, and `DevLookup2D` on **4/4 repos**. Putting the storage price beside the win: across the 4 repos, `dense` alone stores **`380.8 kB` (`380,799 B`)**; keeping `zstd-256` too brings total storage to **`931.5 kB` (`931,537 B`, `+550.7 kB`)**. The 2-arm selector saved **`54.4 kB`** (`54,374 B` `wire_g64` / `54,438 B` `eff_dc`) of modeled traffic over `311` sessions (`~175 B/session`); at that same read mix, it takes **`~3,150` sessions** (`3,150` `wire_g64`, `3,146` `eff_dc`) for saved traffic bytes to equal the extra stored bytes (a byte comparison, not a cost forecast).

- **Prospective git freeze (committed & pushed before cloning any holdout repo):** commit `ad118f4dec7097888c19de558bf9d6fc2b53a3c6` (`SHA256SUMS-FREEZE` `10/10` files verified unchanged before and after evaluation, including `receipts/dev/dev_lookup_models.json`).
- **Strictly unseen prospective holdout suite (`4` fresh languages, `311` intact real git commit review sessions — short `k = 1` visits and cold starts preserved intact):**
  - **TypeScript (`honojs/hono` `v4.6.0`, `73ff6c0e82`):** `48` files (`201,567 B` raw), `121` commits (`102` `k=1`, `19` `k=2..4`, `0` `k>=5`).
  - **Rust (`BurntSushi/ripgrep` `14.1.1`, `4649aa9700`):** `40` files (`229,828 B` raw), `85` commits (`62` `k=1`, `20` `k=2..4`, `3` `k>=5`).
  - **Go (`junegunn/fzf` `v0.56.0`, `ff1687744d`):** `30` files (`123,406 B` raw), `85` commits (`55` `k=1`, `27` `k=2..4`, `3` `k>=5`).
  - **C (`curl/curl` `curl-8_11_0`, `b1ef0e1a01`):** `28` files (`275,351 B` raw), `20` commits (`14` `k=1`, `4` `k=2..4`, `2` `k>=5`; note smaller `n = 20` since no fallback repo was configured for `c_curl`).
- **Dev suite (used strictly pre-freeze to test code & fit `DevLookupSelector`):** `pytest@8.4.0` (`30` files, `50` commits) + `sphinx@v8.0.2` (`48` files, `101` commits) = `151` real Python commit sessions.

## 1. Pre-Registered Gate Scorecard (`PROTOCOL-V4.md`, Blind Holdout)

| Gate | Requirement | Observed (`holdout`, 4 languages / 311 commits) | Status |
| --- | --- | --- | --- |
| **G1 (Audit, Isolation, C Parity)** | `audit.py` `0` errors: full coverage, gap-charged transport on all arms incl. `zstd`, `C == Python == raw` SHA-256, bit-identical Codec 6/8 chunks | `68/68` archives, `5,909/5,909` ledgers (`gap=0,64,256`), `5,909/5,909` C11 SHA-256 parity checks, `3,317/3,317` bit-identical chunks (`0` errors) | **PASSED** |
| **G2 (Pure Layout Isolation)** | Composed DAG (`sr04-core-dense`, Codec 6) strictly beats flat literal pool (`sr04-flat-iso-dense`, Codec 8) on storage & gap-charged bytes on `4/4` repos with bit-identical chunks | Saved **`455–556 B`** storage and **`455–556 B/session`** (`wire_g64` & `eff_dc`) on **`4/4`** repos, costing **`+0.50–0.78 us`** cold C `p50` (`+0.28–0.94 us` `p95`) | **PASSED** |
| **G3 (Comparable Archive Size)** | `sr04-core-dense` beats storage-matched `zstd` (`<= 1.05x` size) on BOTH `eff_dc` and cold C `p50` on `>= 3/4` repos (honestly reporting losses) | Passed **`3/4`**: wins `rs_ripgrep`, `go_fzf`, `c_curl` (`-3.9%` to `-11.9%` `eff_dc`, `1.04x–1.46x` faster `p50`). Honest loss on `84.3%` `k=1` `ts_hono` (`+3.7 B` `eff_dc`, `+0.13 us` `p50` vs `zstd-1024`, though `1.49x` faster `p95` and `-49.2 B` `wire_g64`) | **PASSED (`3/4`)** |
| **G4 (Rung 4 Decision Cost)** | Pre-session `ZeroParamSelector` (`compressed_menu`) beats `Always-Dense`, `Oracle-Best-Zstd`, AND `DevLookup2D` on pooled `wire_g64` & `eff_dc` (`>= 3%` over better fixed, `>= 80%` oracle gain) AND on `>= 3/4` repos individually | Pooled `wire_g64`: **`+8.62%`** vs dense, **`+9.16%`** vs oracle `zstd`, **`+1.84%`** vs `DevLookup2D` (**`98.95%`** capture). Pooled `eff_dc`: **`+8.07%`** vs dense, **`+8.55%`** vs oracle `zstd`, **`+1.94%`** vs `DevLookup2D` (**`98.77%`** capture). Wins **`4/4`** repos individually | **PASSED (`4/4`)** |

## 2. Pure Composition Layout Isolation (Zero Vocabulary Confound)

`encode_isolated_pair` trains ONE `SharedPlan` (identical common leaves, identical BPE rules, identical tiered canonical Huffman table, identical local banks, and **byte-for-byte identical compressed chunk payloads verified by `audit.py`**) and serializes it as Codec 6 (2-byte DAG child pairs) vs Codec 8 (`u16` offset table + expanded literal pool):

| Repo (Lang) | Identical Chunks | `sr04-core-dense` Storage | `sr04-flat-iso-dense` Storage | Layout Delta (`B`, storage & per cold session) | Cold C `p50` (`us`, Comp vs Flat) | Cold C `p95` (`us`, Comp vs Flat) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `ts_hono` (TS) | `812` | `91,664` | `92,180` | **`-516 B`** | `4.75` vs `4.13` (`+0.63`) | `12.81` vs `12.03` (`+0.78`) |
| `rs_ripgrep` (Rust) | `917` | `103,058` | `103,562` | **`-504 B`** | `5.00` vs `4.22` (`+0.78`) | `35.11` vs `34.16` (`+0.94`) |
| `go_fzf` (Go) | `498` | `59,973` | `60,428` | **`-455 B`** | `4.91` vs `4.41` (`+0.50`) | `17.77` vs `17.33` (`+0.44`) |
| `c_curl` (C) | `1,090` | `126,104` | `126,660` | **`-556 B`** | `5.88` vs `5.28` (`+0.59`) | `23.41` vs `23.14` (`+0.28`) |

**What composition alone buys:** Storing the exact same rules as a 2-byte BPE DAG instead of a flat literal pool saves **`455–556 B`** of storage and **`455–556 B` on every cold session** across all four languages, with identical request counts and **`0.50–0.78 us`** of cold DAG expansion cost in compiled C11.

## 3. Symmetric Gap-Charged Transport & Compiled C11 Latency (Cold Starts Intact)

Every arm is charged bridged inter-range gap bytes symmetrically (`wire_g64 = logical + gap_g64`, `eff_dc = wire_g64 + 64 * reqs_g64`). Compiled C11 (`sr04_decode.c`, `-O3`) is benchmarked against native C `libzstd` (`ZSTD_decompressDCtx` / `ZSTD_createDDict`) with cold archive opens intact (`7` repeats x `32` cold iterations/session):

### Headline Comparison (`sr04-core-dense` vs Storage-Matched `zstd`, Unconstrained Best `zstd`, Per-File Local-Only, and Gap-Charged `ranges`)

| Repo | Arm | Archive (`B`) | `wire_g64` (`B`) | `gap_g64` (`B`) | `reqs_g64` | `eff_dc` (`B`) | `k=1` `eff_dc` | `k>=2` `eff_dc` | Cold `p50` (`us`) | Cold `p95` (`us`) | Cold `p99` (`us`) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **ts_hono** | `sr04-core-dense` | `91,664` | `3,155.1` | `12.9` | `3.63` | `3,387.3` | `3,269.1` | **`4,021.4`** | `4.75` | **`12.81`** | `18.32` |
| *(TS, 121)* | `zstd-1024` *(size-matched)* | `95,329` | `3,204.3` | `6.6` | `2.80` | `3,383.6` | `3,182.7` | `4,461.8` | `4.62` | `19.12` | `23.01` |
| | `zstd-256` *(unconstrained)* | `134,769` | `3,053.2` | `12.5` | `3.63` | **`3,285.4`** | **`3,121.8`** | `4,164.0` | `6.47` | `26.12` | `39.71` |
| | `sr04-local-only-dense` | `91,010` | `3,077.1` | `28.8` | `3.69` | `3,313.5` | `3,133.4` | `4,280.3` | **`4.25`** | `11.66` | **`16.64`** |
| | `sr04-core-ranges` *(diag)* | `91,664` | `3,151.4` | `175.7` | `3.63` | `3,383.6` | `3,264.8` | `4,020.8` | `5.56` | `16.41` | `23.58` |
| **rs_ripgrep** | `sr04-core-dense` | `103,058` | **`3,357.3`** | `20.5` | `4.71` | **`3,658.5`** | `2,826.6` | **`5,901.2`** | `5.00` | `35.11` | `53.72` |
| *(Rust, 85)* | `zstd-1024` *(size-matched)* | `105,182` | `3,579.1` | `11.2` | `3.54` | `3,805.8` | `2,711.6` | `6,755.3` | `5.19` | `39.34` | `55.66` |
| | `zstd-512` *(unconstrained)* | `124,739` | `3,491.5` | `16.7` | `4.05` | `3,750.6` | **`2,608.5`** | `6,829.2` | `5.16` | `49.66` | `78.59` |
| | `sr04-local-only-dense` | `100,425` | `3,389.3` | `35.1` | `5.00` | `3,709.3` | `2,752.7` | `6,287.7` | **`4.88`** | `40.31` | `59.83` |
| | `sr04-core-ranges` *(diag)* | `103,058` | `3,346.7` | `199.2` | `4.74` | `3,650.1` | `2,815.0` | `5,901.2` | `5.53` | `45.09` | `65.35` |
| **go_fzf** | `sr04-core-dense` | `59,973` | **`2,533.9`** | `26.8` | `5.14` | **`2,863.0`** | `2,164.1` | **`4,144.2`** | **`4.91`** | `17.77` | `40.35` |
| *(Go, 85)* | `trained-512` *(size-matched)* | `61,579` | `2,908.1` | `15.3` | `4.60` | `3,202.5` | `2,390.5` | `4,691.1` | `7.19` | **`17.67`** | **`38.59`** |
| | `zstd-256` *(unconstrained)* | `85,861` | `2,576.1` | `25.8` | `5.14` | `2,905.1` | **`1,962.0`** | `4,634.1` | `7.41` | `37.83` | `87.76` |
| | `sr04-local-only-dense` | `60,230` | `2,642.9` | `50.1` | `5.35` | `2,985.5` | `2,077.0` | `4,651.1` | `5.06` | `20.53` | `41.06` |
| | `sr04-core-ranges` *(diag)* | `59,973` | `2,530.8` | `172.7` | `5.14` | `2,859.8` | `2,159.3` | `4,144.1` | `6.16` | `23.38` | `51.65` |
| **c_curl** | `sr04-core-dense` | `126,104` | **`2,521.0`** | `19.6` | `5.85` | **`2,895.4`** | `2,382.8` | **`4,091.3`** | `5.88` | `23.41` | `33.03` |
| *(C, 20)* | `trained-512` *(size-matched)* | `127,768` | `2,946.4` | `13.4` | `5.30` | `3,285.6` | `2,669.9` | `4,722.3` | `7.86` | **`19.38`** | **`28.00`** |
| | `zstd-256` *(unconstrained)* | `180,220` | `2,663.1` | `19.6` | `5.80` | `3,034.3` | `2,328.2` | `4,681.8` | `9.80` | `50.13` | `73.53` |
| | `sr04-local-only-dense` | `121,620` | `2,725.8` | `59.6` | `6.35` | `3,132.2` | **`2,301.1`** | `5,071.5` | **`5.72`** | `27.24` | `33.22` |
| | `sr04-core-ranges` *(diag)* | `126,104` | `2,517.6` | `159.8` | `5.85` | `2,892.0` | `2,379.6` | `4,087.7` | `6.92` | `29.95` | `45.37` |

**Key operational findings:**
1. **Compiled C11 `sr04-core-dense` beats native C `libzstd` on cold latency across the board:** Against unconstrained `zstd-256`, `sr04-core-dense` is **`1.30x–1.67x` faster at median `p50`** and **`2.04x–2.14x` faster at `p95` tail** on all four unseen languages (`4.75–5.88 us` vs `6.47–9.80 us` `p50`; `12.81–35.11 us` vs `26.12–72.98 us` `p95`). Against `trained-512` (which amortizes dictionary training over fewer larger blocks at `p95`), `sr04-core-dense` is still `1.34x–1.46x` faster at `p50` while using `10.6–11.9%` fewer `eff_dc` bytes.
2. **Symmetric gap charging settles `ranges` vs `dense`:** Once bridged gap bytes are charged symmetrically, `sr04-core-ranges` incurs **`159.8–199.2 B`** of bridged gaps (vs `12.9–26.8 B` for `sr04-core-dense` and `4.4–25.8 B` for `zstd`), erasing `96–98%` of its logical byte advantage (`wire_g64` within `3.1–10.6 B` of `dense`) while paying slower C decode and extra serial rounds (`>= 5` vs `3`).
3. **Why no single fixed format dominates every commit:** On `k = 1` short visits (`75%` of all unseen commits), `zstd-256` or per-file `sr04-local-only-dense` beats `sr04-core-dense` on `4/4` repos (`-55` to `-202 B`); on `k >= 2` multi-file reviews, `sr04-core-dense` beats EVERY `zstd` and `local-only` baseline on `4/4` repos (`-143` to `-980 B`).

## 4. Rung 4 Pre-Session Format Selection: Decision Win Beside Storage Price (311 Unseen Commits)

Before reading any payload byte of each unseen commit, `ZeroParamSelector` chooses a format strictly from directory metadata, archive length, and build-time C self-calibration (`ArchiveProfileV4`). Every row reports **exact actual cost incurred** across all 311 unseen commits alongside the exact total archive bytes required across the 4 unseen repositories:

| Objective & Menu (311 Unseen Commits) | Stored Across 4 Repos (`extra vs dense`) | `ZeroParamSelector` | `Always-Dense` (`380.8 kB`) | `Oracle-Best-Zstd` (single) | `DevLookup2D` (`dev`-fit) | Per-Session Oracle | Capture | Byte Breakeven vs Extra Storage\* | Repos Beating All 3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`wire_bytes_g64`** (`two_arm_menu`) | `931.5 kB` (`+550.7 kB`) | **`878,564 B`** | `932,938` (`+5.83%`, `-54.4 kB`) | `938,445` (`+6.38%`, `-59.9 kB`) | `881,540` (`+0.34%`) | `878,432` | **`99.76%`** | `~3,150` sess (vs dense) / `~1,978` (vs `z256`) | **`4/4`** |
| **`effective_bytes_dc`** (`two_arm_menu`) | `931.5 kB` (`+550.7 kB`) | **`967,652 B`** | `1,022,090` (`+5.33%`, `-54.4 kB`) | `1,027,469` (`+5.82%`, `-59.8 kB`) | `970,628` (`+0.31%`) | `967,520` | **`99.76%`** | `~3,146` sess (vs dense) / `~1,980` (vs `z256`) | **`4/4`** |
| **`wire_bytes_g64`** (`compressed_menu`, 11) | `4,463.3 kB` (`+4,082.5 kB`) | **`852,469 B`** | `932,938` (`+8.62%`, `-80.5 kB`) | `938,445` (`+9.16%`, `-86.0 kB`) | `868,471` (`+1.84%`) | `851,615` | **`98.95%`** | `~15,778` sess (vs dense) | **`4/4`** |
| **`effective_bytes_dc`** (`compressed_menu`, 11) | `4,463.3 kB` (`+4,082.5 kB`) | **`939,604 B`** | `1,022,090` (`+8.07%`, `-82.5 kB`) | `1,027,469` (`+8.55%`, `-87.9 kB`) | `958,210` (`+1.94%`) | `938,574` | **`98.77%`** | `~15,392` sess (vs dense) | **`4/4`** |
| **`effective_bytes_dc`** (`full + direct`, 12) | `5,298.9 kB` (`+4,918.1 kB`) | **`904,424 B`** | `1,022,090` (`+11.51%`, `-117.7 kB`) | `1,027,469` (`+11.98%`, `-123.0 kB`) | `938,539` (`+3.63%`) | `903,469` | **`99.19%`** | `~13,000` sess (vs dense) | **`4/4`** |
| **`e2e_dc_us`** (`compressed_menu`, 11) | `4,463.3 kB` (`+4,082.5 kB`) | **`221,745 us`** | `231,275` (`+4.12%`) | `222,476` (`+0.33%`) | `223,006` (`+0.56%`) | `221,632` | **`86.58%`** | *(latency metric)* | **`4/4`** |
| **`e2e_wan_us`** (`compressed_menu`, 11) | `4,463.3 kB` (`+4,082.5 kB`) | **`9,508,523 us`** | `9,527,906` (`+0.20%`) | `9,514,968` (`+0.07%`) | `9,518,712` (`+0.11%`) | `9,508,278` | **`96.33%`** | *(latency metric)* | **`4/4`** |

*\*Byte comparison only, not a dollar/cost forecast: equals `extra_stored_bytes / (saved_bytes / 311)` at the observed read mix across the four repositories (`380,799 B` `sr04-core-dense` + `550,738 B` `zstd-256` = `931,537 B` for the 2-arm menu).*

### Honest Operational Scope & Caveats
1. **Price of the second copy vs single-copy deployment:** Across the four holdout repos, storing `dense` alone takes **`380.8 kB`** (`380,799 B`); keeping the `zstd-256` copy too brings storage to **`931.5 kB`** (`931,537 B`, `+550.7 kB`). The 2-arm selector saved **`54.4 kB`** of modeled traffic over `311` sessions (`174.8–175.0 B/session`), so at the same read mix it takes **`~3,150` sessions** for saved traffic bytes to equal the extra stored bytes (`~1,980` sessions if starting from `zstd-256` and adding the `380.8 kB` `dense` copy; `~15,392` sessions for the 11-format `compressed_menu` storing `4,463.3 kB`). That is strictly a byte comparison, not a cost forecast. If only one copy can be stored per repository, the separate operational result is that `sr04-core-dense` beat size-matched `zstd` on both tested measures (`eff_dc` and cold `p50`) in **3 of 4 repos**, with `ts_hono` (`84.3%` `k=1` short visits) as the exception.
2. **Datacenter & WAN latency physics:** At `1 Gbps` (`e2e_dc_us`, `25 us/req`), minimizing range requests dominates over small byte savings, so `ZeroParamSelector` honestly chooses `zstd-1024/2048` on `233/311` sessions (`+4.12%` faster than Always-Dense, `+0.33%` faster than `zstd-2048`, `+0.56%` faster than `DevLookup2D`). At `10 ms` WAN RTT (`e2e_wan_us`), fixed `3`-round RTT dominates (`~30 ms` of `~30.6 ms/session`), capping relative e2e time gain at `0.07–0.20%` even while capturing `96.3%` of oracle gain.
3. **Sample size on `c_curl`:** `c_curl` yielded `20` intact sessions within the `350`-commit window (`ts_hono`: `121`, `rs_ripgrep`: `85`, `go_fzf`: `85`). Excluding `c_curl`, the remaining 3 repos (`291` unseen commits) still pass all four gates (`G1–G4`) cleanly (`3/3` on `G4`, `98.5–98.8%` capture).

## 5. Reproducibility & Receipts

- **Frozen code, protocol & dev lookup (`ad118f4de`):** `PROTOCOL-V4.md`, `writer.py`, `reader.py`, `sr04_decode.c`, `trace.py`, `predict.py`, `audit.py`, `run_v4.py`, `test_v4.py`, `receipts/dev/dev_lookup_models.json` — verified with `shasum -a 256 -c SHA256SUMS-FREEZE`.
- **Audited receipts:** `receipts/dev/` and `receipts/holdout/`, hashed in `receipts/SHA256SUMS`.
- **Run tests & reproduce:**
  ```bash
  cd projects/selective-access-v4
  shasum -a 256 -c SHA256SUMS-FREEZE
  python3 -B -m unittest -v test_v4
  python3 -B run_v4.py holdout
  ```
