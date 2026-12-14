# Selective Access v2 (`SR02`): Tiered Canonical Huffman + Token-LZ Over Demand-Paged Shared-Core Dictionaries

**Verdict (independently audited cross-language Rung 3; `H1` and `H2` passed, `H3` crossover transferred 94.6%/100% with unconditional `k=2` net-sum caveat):**
Upgrading `SR01`'s fixed-width `Core + Local` archive to **`SR02`** (144 shared-core BPE rules + 16 frequency-pruned local rules + compact ~19-byte tiered canonical Huffman code table + cost-aware intra-block token-LZ back-references, all strictly demand-paged through `Meter`) closes both gaps identified in the `SR01` Rung 2 audit:
1. Cuts warm marginal read cost (`k = 2..10`) from `432.2 B` (`SR01 core`) to **`327.9 B`** on Python/reST dev (`pytest`, `Django`, `Sphinx`) and from `358.4 B` to **`263.3 B`** on the git-frozen cross-language JavaScript holdout (`three@0.185.0 -> 0.186.0`, commit `b3a34c01a`), beating `trained-1024` zstd (`345.1 B` dev; `263.6 B` holdout; `sr02-core` reaches `324.5 B` / `253.9 B`) without paying a monolithic 1,024-byte cold dictionary cliff.
2. Pareto-dominates every 256-byte `zstd` baseline (`plain`, `trained-256`, `trained-512`, `trained-1024`) and every `SR01` vocabulary baseline simultaneously on **archive storage**, **`k = 5` reads**, **`k = 10` reads**, and **warm marginal bytes/read** on both Python/reST dev and unseen JavaScript `three.js`.
3. Shifts the `k = 2` crossover against plain indexed `zstd` down by a full block to **`total_blocks >= 6`**, which transfers unrefitted across languages to `three.js` disjoint later hunks at **`53/56` (94.6%)** on `>= 6` blocks and **`45/45` (100%)** on `>= 7` blocks vs **`7/142` (4.9%)** on `<= 5` blocks.

**Honest gate accounting (`PROTOCOL-V2.md`, frozen at commit `b3a34c01a` before fetching `three.js`):**
- **`H1` (Independent from-scratch audit): PASSED.** `audit.py` independently parsed raw `SR02` bytes and verified `45/45` archives, `540/540` whole-file reconstructions, `10,752/10,752` multi-read (`k = 1, 2, 5, 10`) cost ledgers, and `1,188/1,188` disjoint later-hunk reads on `three.js` (plus `45` archives, `540` files, `10,752` multi-read ledgers, and `1,374` later-hunk reads on dev) with `0` errors.
- **`H2` (Multi-read Pareto transfer on `three.js` `diff`, 256 B blocks): PASSED (all clauses).** `sr02-core-local` beat every 256 B `zstd` baseline and `SR01 core` on storage (`66,615 B` vs `70,015–102,213 B`), `k = 5` (`2,161.9 B` vs `2,309.2–2,940.9 B`), `k = 10` (`3,416.7 B` vs `3,819.3–4,280.2 B`), and warm marginal (`263.26 B` vs `263.61–358.37 B`).
- **`H3` (Crossover transfer on disjoint `three.js` later hunks, `198` pairs): PARTIAL PASS.** The frozen `>= 6` crossover rule transferred cleanly (`53/56` vs `7/142`; `45/45` on `>= 7`), and `sr02-core-local` beat `trained-256` and `trained-1024` on `198/198` pairs (`+22,570 B` and `+157,103 B`), cutting `SR01 core`'s `-15,513 B` deficit against plain `zstd` to `-2,631 B`. However, the unconditional `k = 2` net-sum sub-clause over all `198` pairs missed `> 0` (`-2,631 B`, `-13.3 B/pair`) because `71.7%` (`142/198`) of `three.js` later pairs touched `<= 5` blocks where plain `zstd`'s zero-dictionary start still beats `SR02` on a single 2-file read. Because `H3`'s unconditional `k = 2` net-sum sub-clause did not pass, we claim **scoped cross-language Rung 3**, not Rung 4.

---

## 1. Independent Cross-Language Holdout — `three@0.185.0 -> 0.186.0` (36 unseen `.js` files, 3 disjoint groups)

Receipts: `receipts/threejs_holdout/{manifest.json,archives.json,summary.csv,later.csv,audit.json}`. All 6 frozen code/protocol files verified `OK` against `SHA256SUMS-FREEZE` (`b3a34c01a`) prior to npm download.

### Multi-Read Amortization (`diff` hunks, 256 B blocks + controls)

| Arm | Block | Stored (B) | `k = 1` cold | `k = 2` warm | `k = 2` total | `k = 5` total | `k = 10` total | Warm marginal (`k=2..10`) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `zstd` (`-19`, no dict) | 256 | 102,213 | **949.25** | 342.92 | **1,292.17** | 2,309.19 | 4,038.92 | 343.30 |
| `trained-256` (`zstd -19`, 256 B dict) | 256 | 88,370 | 1,157.69 | 295.36 | 1,453.06 | 2,328.73 | 3,819.25 | 295.73 |
| `trained-512` (`zstd -19`, 512 B dict) | 256 | 82,412 | 1,399.33 | 281.00 | 1,680.33 | 2,513.20 | 3,932.64 | 281.48 |
| `trained-1024` (`zstd -19`, 1024 B dict) | 256 | 78,938 | 1,893.58 | **263.25** | 2,156.83 | 2,940.90 | 4,266.08 | 263.61 |
| `SR01 global` (composed, 256 IDs) | 256 | 83,374 | 1,075.22 | 358.92 | 1,434.14 | 2,368.82 | 3,818.92 | 304.85 |
| `SR01 core` (32 shared + local) | 256 | 70,015 | 1,054.89 | 375.05 | 1,429.94 | 2,501.77 | 4,280.21 | 358.37 |
| `sr02-core-local-nolz` *(ablation, no LZ)* | 256 | 74,610 | 1,076.53 | 345.91 | 1,422.44 | 2,321.87 | 3,734.03 | 295.28 |
| **`sr02-core-local`** *(primary, 144+16, LZ)* | 256 | **66,615** | 1,047.39 | 314.11 | 1,361.49 | 2,161.92 | 3,416.69 | 263.26 |
| **`sr02-core`** *(160 shared, 0 local, LZ)* | 256 | 69,199 | 1,042.75 | 308.00 | 1,350.75 | **2,126.10** | **3,327.39** | **253.85** |
| *Control: `direct` raw byte-range* | 0 | 152,153 | 917.56 | 311.22 | 1,228.78 | 2,148.18 | 3,725.02 | 311.94 |
| *Control: `trained-1024` storage floor* | 8,192 | 44,881 | 2,741.17 | 1,110.83 | 3,852.00 | 7,182.16 | 12,811.96 | 1,118.98 |

- **`64B` reads on `three.js` (`k = 10`):** `sr02-core` (`2,264.23 B`) and `sr02-core-local` (`2,368.57 B`) beat every compressed 256 B baseline (`trained-256` `2,481.65 B`, `zstd` `2,492.08 B`, `SR01 core` `3,011.59 B`, `trained-1024` `3,065.26 B`), while `direct` raw remains smallest for tiny 64 B excerpts (`1,246.33 B` at `152,153 B` storage).
- **Disjoint `three.js` later hunks (`198` unrefitted pairs, `k = 2`):**
  - `sr02-core-local` vs `zstd`: `60/198` overall (`-2,631 B` net); **`<= 5` blocks: `7/142` (4.9%)**; **`>= 6` blocks: `53/56` (94.6%)**; **`>= 7` blocks: `45/45` (100%)**.
  - `sr02-core` vs `zstd`: `62/198` overall (`-1,611 B` net); `<= 5`: `8/142`; `>= 6`: `54/56` (96.4%); `>= 7`: `45/45` (100%).
  - `sr02-core-local` vs `trained-256`: **`198/198` (100%, `+22,570 B`)**; vs `trained-1024`: **`198/198` (100%, `+157,103 B`)**.
  - `SR01 core` vs `zstd` (for reference): `40/198` (`-15,513 B` net); `<= 5`: `0/142`; `>= 6`: `40/56`; `>= 7`: `38/45`.

---

## 2. Development Corpus — Python/reST (`pytest`, `Django`, `Sphinx`, 36 files)

Receipts: `receipts/dev/{manifest.json,archives.json,summary.csv,later.csv,audit.json}`.

| Arm (256 B `diff` + controls) | Block | Stored (B) | `k = 1` cold | `k = 2` warm | `k = 2` total | `k = 5` total | `k = 10` total | Warm marginal (`k=2..10`) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `zstd` (`-19`, no dict) | 256 | 86,500 | **1,030.69** | 452.03 | 1,482.72 | 2,825.87 | 5,133.43 | 455.86 |
| `trained-256` (`zstd -19`, 256 B dict) | 256 | 76,713 | 1,232.00 | 397.33 | 1,629.33 | 2,809.56 | 4,838.48 | 400.72 |
| `trained-1024` (`zstd -19`, 1024 B dict) | 256 | 70,678 | 1,944.64 | **341.97** | 2,286.61 | 3,295.40 | 5,050.24 | 345.07 |
| `SR01 global` (composed, 256 IDs) | 256 | 68,966 | 1,133.03 | 427.02 | 1,560.05 | 2,680.09 | 4,531.31 | 377.59 |
| `SR01 core` (32 shared + local) | 256 | 58,669 | 1,101.06 | 445.21 | 1,546.26 | 2,818.45 | 4,990.56 | 432.17 |
| `sr02-core-local-nolz` *(ablation)* | 256 | 61,021 | 1,122.00 | 404.17 | 1,526.17 | 2,588.10 | 4,331.39 | 356.60 |
| **`sr02-core-local`** *(primary)* | 256 | **55,691** | 1,094.67 | 375.52 | **1,470.18** | 2,446.91 | 4,045.62 | 327.88 |
| **`sr02-core`** *(160 shared, 0 local)* | 256 | 57,907 | 1,097.56 | 374.64 | 1,472.19 | **2,438.76** | **4,018.35** | **324.53** |
| *Control: `direct` raw byte-range* | 0 | 134,979 | 1,066.42 | 487.75 | 1,554.17 | 3,010.50 | 5,499.18 | 492.53 |
| *Control: `trained-1024` storage floor* | 8,192 | 42,303 | 2,644.19 | 1,041.53 | 3,685.72 | 6,802.20 | 12,059.60 | 1,046.16 |

- **Disjoint dev later hunks (`229` pairs, `k = 2`):** `sr02-core-local` beat plain `zstd` on `117/229` pairs (`+12,610 B` net vs `SR01 core`'s `+448 B`): `<= 5`: `11/115`; **`>= 6`: `106/114` (93.0%)**; **`>= 7`: `74/74` (100%)**; and beat `trained-256` and `trained-1024` on `229/229` pairs (`+41,403 B` and `+195,301 B`).

---

## 3. Why `SR02` Worked (Ablation Breakdown)
Comparing `SR01 core` -> `sr02-core-local-nolz` -> `sr02-core-local` -> `sr02-core` isolates each gain:
1. **Rebalancing shared vs. local definitions + compact tiered canonical Huffman (`sr02-core-local-nolz`):** Raising shared rules from `32` to `144`, pruning local rules to `<= 16` (`min_freq >= 8`), sorting shared leaves by corpus frequency (0 extra wire bytes), and encoding the canonical Huffman lengths in `~18–22` bytes cuts `k = 10` on `three.js` from `4,280.2 B` -> `3,734.0 B` (`-546.2 B`).
2. **Cost-aware intra-block token-LZ (`sr02-core-local`):** Capturing intra-chunk repeats without unshared local dictionary overhead cuts `three.js` `k = 10` another `-317.3 B` (`3,734.0 -> 3,416.7 B`) and cuts stored bytes from `74,610 -> 66,615 B` (`-10.7%`).
3. **Pure shared core + token-LZ (`sr02-core`, `0` local rules):** Trading `2,584 B` of storage (`66,615 -> 69,199 B`) eliminates per-file local definitions completely, improving `k = 5` (`2,126.1 B`), `k = 10` (`3,327.4 B`), and warm marginal (`253.85 B/read`).

## 4. Replay
```sh
cd projects/selective-access-v2
shasum -a 256 -c SHA256SUMS-FREEZE
python3 -B -m unittest test_access
D=$(mktemp -d)
python3 -B run_suite.py dev "$D/dev" "$D/cache" && python3 -B audit.py "$D/dev"
python3 -B run_suite.py threejs_holdout "$D/threejs" "$D/cache" && python3 -B audit.py "$D/threejs"
```
