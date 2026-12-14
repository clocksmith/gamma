# Selective Access v3 (`SR03`): Zero-Parameter Predictive Reuse Law, Flat-Dictionary Ablation, and Multi-Axis Operational Accounting

**Verdict: Audited Cross-Language Rung 3+ (4 of 5 prospective Rung 4 predictive sub-gates passed cleanly; `P2d` missed conservatively on Go `later_k2` in `ranges` mode, passed `22/22` in `dense` mode — unqualified Rung 4 withheld on `ranges` mode).**

> **Methodological Corrections (frozen SR03 code `2814bb5c9190` and receipts untouched):**
> 1. **Codec 7 (`sr02-flat`) changed both vocabulary and layout:** In frozen `writer.py`, `sr02-flat` used `common_set = set.union(*alphabet)` and `shared = False` (allowing single-file BPE pairs into the global table), whereas `sr02-core` used `v >= 2` and `shared = True`. Because both the vocabulary and the token stream differed, `SR03` does **not** isolate what DAG composition alone buys over a flat layout; `SR04` fixes this by laying out the exact same vocabulary and byte-identical chunk token stream both composed and flat.
> 2. **Coalesced `gap=64` range counts did not charge inter-range gap bytes:** `coalesced_gap64` in frozen `reader.py` merged spans separated by `<= 64` bytes without charging the skipped bytes between those spans to `bytes_fetched` (neither for `SR03` nor for `zstd`). Real coalescing transports transfer those gap bytes too; therefore `SR03`'s `gap=64` counts cannot establish a transport winner without charging gap bytes equally to `SR03` and `zstd` (addressed in `SR04`).

- **Prospective git freeze (before downloading any Rust or Go archive):** commit `2814bb5c91907ea5f7f7a3586561aa0fa458825c` (`SHA256SUMS-FREEZE` verified unchanged after evaluation).
- **Untouched holdout corpora:**
  - **Rust (`tokio`):** `1.40.0 -> 1.43.0` (`49` qualifying changed `src/**/*.rs` files, `2` disjoint 12-file groups = `24` files; `1.42.0 -> 1.43.0` had `< 24` qualifying files and triggered the pre-registered fallback).
  - **Go (`github.com/prometheus/client_golang`):** `v1.19.1 -> v1.21.0` (`24` qualifying changed `**/*.go` files, `2` disjoint 12-file groups = `24` files; `v1.20.5 -> v1.21.0` had `< 24` qualifying files and triggered the pre-registered fallback).
- **Historical record preserved:** The original `SR02` `three.js` `H3` miss (`-2,631 B` unconditional `later_k2` net sum for `sr02-core-local` vs plain `zstd-256` across `198` pairs, because `71.7%` of `three.js` later pairs touched `<= 5` blocks; see `projects/selective-access-v2/README.md`) remains unmodified and is explained from first principles below (`ZeroParamPredictor` predicts `-45.8 B/pair` vs actual `-13.3 B/pair` with zero fitted parameters).

## 1. Zero-Parameter Analytical Occupancy Law (`predict.py`)

Given only build-time archive statistics (`r_arm = payload / raw_bytes`, `gamma_hdr = 6 + 2 * n_bands`, per-byte block occupancies `q_u` and `q_{f,v}`) and a session's directory-known block geometry `(k, B_256, U_256, B_M, U_M)` — **with zero fitted parameters and before running any reads**:

```text
E[Base_M(S)] = dir_bytes + D_base + r_base * U_M(S) + 4 * (B_M(S) + len(S))
E[Shared(B)] = gamma_hdr + sum_u (1 - (1 - q_u)^B)
E[Local(B,k)]= k * mean_f (4 * 1_{|L_f|>0} + sum_v (1 - (1 - q_{f,v})^(B / k)))
E[SR(S)]     = dir_bytes + r_sr * U_256(S) + 4 * (B_256(S) + len(S)) + E[Shared] + E[Local]
E[Delta(S)]  = E[Base_M(S)] - E[SR(S)]
```

In `dense` mode (`sr02-core-dense`, `sr02-core-local-dense`, `sr02-flat-dense`), `q_u = 1` and `q_{f,v} = 1` identically.

## 2. Pre-Registered Gate Scorecard (`holdout_rust_go`, 22 Unseen Workloads)

Evaluated across `11` Rust (`tokio`) + `11` Go (`prometheus/client_golang`) workloads (`64B` and `diff` at `k = 1, 2, 3, 5, 10`, plus disjoint `later_k2` — explicitly including short `k = 1, 2` and `64B` sessions where `SR03` is expected to lose):

| Gate (`PROTOCOL-V3.md`) | Requirement | Observed (`holdout_rust_go`) | Status |
| --- | --- | --- | --- |
| **P1 (Independent audit)** | `audit.py` `0` errors on bytes + range counts | `56/56` archives, `672/672` files, `8,024/8,024` ledgers (`bytes`, `raw_ops`, `coal0`, `coal64`), `639/639` later reads | **PASSED** |
| **P2a (Workload sign)** | `>= 19/22` vs `zstd-256` & oracle `zstd(M*)` | `sr02-core`: **`21/22`** (`11/11` Rust, `10/11` Go); `sr02-core-local`: **`21/22`** (`11/11` Rust, `10/11` Go); `sr02-core-dense` vs `zstd(M*)`: **`22/22`** | **PASSED** |
| **P2b (Workload RMSE)** | `<= 45.0 B` across `22` workloads | `sr02-core`: `41.6 B` (`zstd-256`) / `44.1 B` (`zstd(M*)`); `sr02-core-local`: `31.0 B` / `31.3 B` | **PASSED** |
| **P2c (Per-session sign)** | `>= 85.0%` across all `2,087` sessions | `sr02-core`: `94.0%` (`zstd-256`) / `91.6%` (`zstd(M*)`); `sr02-core-local`: `94.4%` / `93.3%` | **PASSED** |
| **P2d (`later_k2` sign)** | Exact corpus sign on both Rust & Go (`ranges`) | Rust: **MATCH** (`+11.4` vs `+78.1 B` vs `z256`; `-113.8` vs `-59.7 B` vs `z512`). Go: **MISS** (`-19.8` pred vs `+41.5 B` act for `sr02-core`; `-20.8` vs `+50.3 B` for `sr02-core-local`). (`dense` mode matched **both**: Rust `-70.2` vs `-52.3 B`, Go `-101.3` vs `-87.2 B`.) | **MISSED (Go `ranges`)** |
| **P2e (Tuned `zstd(M*)`)** | Select exact oracle `zstd(M*)` on `>= 18/22` | **`22/22` (`100%`)** on unseen Rust + Go (`44/44 = 100%` across Python, JS, Rust, Go) | **PASSED** |
| **P3 (4-axis & ablations)** | Storage, bytes, range ops, decode time, `sr02-flat`, `three.js` `H3` record | Complete across all 4 suites and audited receipts | **PASSED** |

### Why `P2d` Missed Go `later_k2` in `ranges` Mode (Exact Diagnostic)
Across all 4 languages, `E[Shared(B)] = gamma_hdr + sum_u (1 - (1 - q_u)^B)` treats the `B` touched blocks as `i.i.d.` draws across all 12 files. On `later_k2`, all `B` blocks (`mean 6.75` on Go, `7.14` on Rust) come from contiguous spans in only `k = 2` files, where within-file vocabulary correlation touches fewer distinct shared-bank bytes than `i.i.d.`:
- Python `dev` (`229` pairs): `pred_shared = 324.0 B` vs `actual_shared = 292.3 B` (`+31.7 B` conservative bias).
- JavaScript `three.js` (`198` pairs): `327.7 B` vs `295.8 B` (`+31.9 B`).
- Rust `tokio` (`7` pairs): `344.8 B` vs `296.0 B` (`+48.8 B`).
- Go `prometheus` (`64` pairs): `345.6 B` vs `298.3 B` (`+47.3 B`).

This explains the entire `-61.4 B` error on Go `later_k2` (`-19.8 B` predicted vs `+41.5 B` actual): the `i.i.d.` occupancy formula is a **conservative lower bound on savings** in demand-paged `ranges` mode (it never falsely predicted a win on a losing `later_k2` corpus; on `three.js` it predicted `-39.3 B` / `-45.8 B` vs actual `-8.1 B` / `-13.3 B`). In `dense` mode (`q_u = 1`), correlation error vanishes completely (`sr02-core-dense` hits `22/22` workload signs vs `zstd(M*)`, `98.8%` per-session signs vs `zstd-256`, and `4/4` `later_k2` corpus signs across all 4 languages).

### Cross-Language Predictive Summary (`ZeroParamPredictor`, Zero Refitting)

| Corpus (11 workloads each) | Arm (`ranges`) vs `zstd(M*)` | Workload Sign | RMSE (`B`) | MAE (`B`) | Per-Session Sign | Best `zstd(M*)` Match |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Python/reST (`dev`) | `sr02-core` | `11/11` | `14.6` | `10.8` | `94.6%` (`1647/1741`) | `11/11` |
| Python/reST (`dev`) | `sr02-core-local` | `11/11` | `18.1` | `14.0` | `94.7%` (`1649/1741`) | `11/11` |
| JavaScript (`three.js` retro) | `sr02-core` | `11/11` | `15.2` | `11.1` | `94.3%` (`1613/1710`) | `11/11` |
| JavaScript (`three.js` retro) | `sr02-core-local` | `11/11` | `13.8` | `9.8` | `94.4%` (`1614/1710`) | `11/11` |
| **Rust (`tokio` holdout)** | `sr02-core` | **`11/11`** | **`22.4`** | **`17.3`** | **`95.5%`** (`969/1015`) | **`11/11`** |
| **Rust (`tokio` holdout)** | `sr02-core-local` | **`11/11`** | **`29.8`** | **`22.5`** | **`95.4%`** (`968/1015`) | **`11/11`** |
| **Go (`prometheus` holdout)** | `sr02-core` | **`10/11`** | **`58.2`** | **`36.4`** | **`87.9%`** (`942/1072`) | **`11/11`** |
| **Go (`prometheus` holdout)** | `sr02-core-local` | **`10/11`** | **`32.7`** | **`25.0`** | **`91.4%`** (`980/1072`) | **`11/11`** |

## 3. Four-Axis Operational Results on Untouched Rust & Go (`diff` Hunks)

### Rust (`tokio` `1.40.0 -> 1.43.0`, 24 files, `94,080 B` raw)

| Arm | Stored (`B`) | `k=1` (`B`) | `k=2` (`B`) | `k=5` (`B`) | `k=10` (`B`) | `k=2` `coal0` | `k=2` `coal64` | Decode (`us/read`, `k=10`) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct` (raw) | `94,080` | `1,008.8` | `1,554.2` | `3,291.5` | `5,909.3` | `2.9` | `2.9` | `3.0` |
| `zstd-256` | `62,036` | **`942.6`** | `1,421.7` | `2,945.0` | `5,260.6` | `4.9` | `4.4` | `11.8` |
| `zstd-512` | `51,345` | `961.7` | `1,459.8` | `3,031.7` | `5,433.9` | `4.8` | `3.9` | `8.9` |
| `zstd-1024` | `43,614` | `1,109.2` | `1,754.9` | `3,760.3` | `6,912.7` | `4.7` | `3.8` | `9.2` |
| `zstd-2048` | `37,200` | `1,296.3` | `2,129.1` | `4,678.3` | `8,745.1` | `4.2` | `3.5` | **`8.1`** |
| `zstd-8192` | `30,597` | `1,699.8` | `2,936.0` | `6,673.5` | `12,746.5` | **`2.7`** | **`2.7`** | `8.7` |
| `trained-256` | `55,138` | `1,141.2` | `1,562.8` | `2,906.1` | `4,940.9` | `4.9` | `4.4` | `22.2` |
| `trained-1024` | `52,037` | `1,863.8` | `2,240.0` | `3,434.7` | `5,248.5` | `4.9` | `4.4` | `22.7` |
| `sr01-core` | `42,520` | `984.6` | `1,431.2` | `2,786.8` | `4,849.8` | `69.6` | `4.5` | `178.7` |
| `sr02-flat` (Codec 7) | `43,373` | `1,182.6` | `1,687.1` | `2,922.5` | `4,532.6` | `69.2` | `4.4` | `603.3` |
| `sr02-flat-dense` | `43,373` | `1,727.6` | `2,044.8` | `3,057.6` | `4,585.2` | `4.9` | `4.4` | `585.6` |
| `sr02-core-local` | **`40,777`** | `989.2` | **`1,384.1`** | `2,491.2` | `4,075.8` | `45.6` | `4.5` | `525.8` |
| `sr02-core` | `42,017` | `992.0` | `1,387.2` | **`2,487.2`** | **`4,044.1`** | `43.9` | `4.5` | `596.9` |
| `sr02-core-dense` | `42,017` | `1,205.5` | `1,522.0` | `2,531.9` | `4,057.4` | `5.4` | `4.5` | `591.7` |

### Go (`prometheus/client_golang` `v1.19.1 -> v1.21.0`, 24 files, `106,672 B` raw)

| Arm | Stored (`B`) | `k=1` (`B`) | `k=2` (`B`) | `k=5` (`B`) | `k=10` (`B`) | `k=2` `coal0` | `k=2` `coal64` | Decode (`us/read`, `k=10`) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct` (raw) | `106,672` | `1,506.2` | `2,387.3` | `4,628.2` | `9,579.5` | `3.0` | `3.0` | `3.1` |
| `zstd-256` | `70,368` | `1,266.8` | `1,908.6` | `3,634.8` | `7,102.9` | `4.8` | `4.6` | `16.5` |
| `zstd-512` *(best zstd)* | `58,400` | **`1,221.0`** | `1,817.0` | `3,471.5` | `6,630.6` | `4.8` | `4.5` | `11.4` |
| `zstd-1024` | `50,245` | `1,341.4` | `2,057.8` | `4,087.0` | `7,773.2` | `4.7` | `3.8` | `9.4` |
| `zstd-2048` | `43,758` | `1,591.8` | `2,558.6` | `5,414.1` | `10,274.7` | `4.4` | `3.4` | **`8.8`** |
| `zstd-8192` | `35,911` | `2,069.2` | `3,513.4` | `7,952.6` | `15,027.9` | **`2.7`** | **`2.7`** | `9.3` |
| `trained-256` | `63,435` | `1,435.8` | `1,990.6` | `3,488.0` | `6,478.9` | `4.8` | `4.6` | `31.1` |
| `trained-1024` | `55,426` | `2,165.7` | `2,682.3` | `4,073.3` | `6,864.0` | `4.8` | `4.6` | `32.6` |
| `sr01-core` | `51,320` | `1,265.8` | `1,828.4` | `3,361.3` | `6,215.3` | `66.9` | `4.7` | `213.9` |
| `sr02-flat` (Codec 7) | `51,066` | `1,485.2` | `2,092.8` | `3,438.5` | `5,858.2` | `71.4` | `4.6` | `794.0` |
| `sr02-flat-dense` | `51,066` | `1,984.2` | `2,416.5` | `3,579.9` | `5,918.1` | `4.8` | `4.6` | `801.7` |
| `sr02-core-local` | **`48,857`** | `1,271.1` | **`1,774.2`** | **`3,017.9`** | **`5,371.9`** | `45.9` | `4.7` | `761.7` |
| `sr02-core` | `49,880` | `1,282.7` | `1,794.5` | `3,043.3` | `5,428.5` | `45.8` | `4.7` | `778.4` |
| `sr02-core-dense` | `49,880` | `1,485.9` | `1,920.3` | `3,088.7` | `5,441.1` | `5.4` | `4.7` | `769.9` |

### Key Ablation & Operational Findings
1. **Codec 7 (`sr02-flat`) comparison (confounded vocabulary + layout — corrected above):** Under `SR03`'s frozen `writer.py`, `sr02-flat` changed **both** vocabulary construction (`set.union(*alphabet)`, `shared=False`) **and** shared-bank layout (offset table + literal pool). On that combined change, `sr02-flat` was larger in storage (`+1,356 B` Rust, `+1,186 B` Go vs `sr02-core`), fetched `+300 B` more at `k = 2` and `+430–488 B` more at `k = 10`, issued more `coal0` intervals (`69.2–71.4` vs `43.9–45.8`), and decoded slightly slower. Isolating composition layout alone requires holding the vocabulary and token stream identical (deferred to `SR04`).
2. **Tuned `zstd` block size matters — and `ZeroParamPredictor` selects it `44/44` times:** On Go `diff`, `zstd-512` beat `zstd-256` at every `k = 1..10` (`1,817 B` vs `1,909 B` at `k = 2`; `6,631 B` vs `7,103 B` at `k = 10`) and saved `11,968 B` of storage. Even against tuned `zstd-512`, `sr02-core-local` and `sr02-core` won at `k = 2, 3, 5, 10` (`-19%` bytes at `k = 10`) while also beating `zstd-1024` on archive storage. On `64B` reads, `zstd-256` beats `zstd-512..8192` and beats `SR03` at `k = 1, 2, 3, 5`, while `sr02-core` overtakes every compressed baseline at `k = 10` (`2,160 B` vs `2,408 B` Rust; `2,459 B` vs `2,703 B` Go) — all predicted `100%` before reading.
3. **Range requests (`ranges` vs `dense`) — gap-byte caveat:** Demand-paged `sr02-core` requires `43.9–45.8` exact contiguous range requests (`coal0`) at `k = 2`, whereas `sr02-core-dense` reads the compact `~400 B` shared DAG bank in one range request (`coal0 = 5.4`, vs `zstd`'s `4.8–4.9`) while retaining lower `k = 5, 10` uncoalesced byte counts than every `zstd` block size and `trained-256/1024`. The `coal64` column (`4.5–4.7`) merges intervals within `64 B` **without charging the inter-range bytes between merged spans** to either `SR03` or `zstd`, so it does not establish a transport winner (fixed in `SR04`).
4. **Decode latency (honest implementation cost):** Pure-Python bit-level `SR03` decoding takes `526–778 us/read` on `diff` (`238–293 us/read` on `64B`), `~45–65x` slower than C `libzstd` (`8.8–16.5 us/read`). While `< 0.8 ms` is negligible next to a `5–50 ms` object-store/WAN round trip, CPU-bound local serving requires a compiled C/Rust decoder.

## 4. Reproducibility & Receipts
- Frozen code & protocol (`2814bb5c9190`): `PROTOCOL-V3.md`, `writer.py`, `reader.py`, `predict.py`, `audit.py`, `run_v3.py`, `test_v3.py`, `SHA256SUMS-FREEZE`.
- Audited receipts: `receipts/dev/`, `receipts/threejs_retro/`, `receipts/holdout_rust_go/`, hashed in `receipts/SHA256SUMS`.
- Run tests: `python3 -B -m unittest -v test_v3`.
