# Follow-Up Experiments: `Peel(2s) -> Old Six-Bit` Cascade and Exact `160`-Byte Cap Toggle

**Receipt provenance (host `suby`, Linux `x86_64` `6.8.0-90-generic`, Python `3.12.3`, `taskset -c 0`, sequential 1-job-at-a-time execution under `4 GiB` `RLIMIT_AS`):**
- Frozen solvers (zero solver edits, matching `SHA256SUMS-PEEL-SUITE`):
  - `peel_solver.py`: `084e12c45154cf689b735f292bed29a8238cc2ec5fdc52f577068b0570b1b33c`
  - `verify_peel.py`: `6ffb5f6990a9389485dfd1dc0066844f1102018bfeee29b7b51773968801eceb`
  - `../hybrid.py`: `e2a843700e9df6ff2c373921e2e4e02fc09ce879da30329a2f1dbbdfe05a74b4`
  - `../verify_independent.py`: `dabbce2d978eeffd8e1ae13cf0c331f5dc6ef14c054e0e9688e88508a2a942c0`
- Runner & artifacts: [run_cascade_and_cap_toggle.py](run_cascade_and_cap_toggle.py), [cascade-receipt.json](cascade-receipt.json), [cap-toggle-receipt.json](cap-toggle-receipt.json), [cascade-cap-toggle.jsonl](cascade-cap-toggle.jsonl).
- Soundness: **`0` contradictions**, and **`100%` independent replay pass** (`replay_ok: true` for every certified `UNSAT` and `SAT` answer in both experiments).

---

## Experiment B: Frozen `Peel(2.0 s) -> Old Six-Bit` Cascade vs `Old Six-Bit` Alone

**Design:** Across all `43` Stratum A (`W2_cap160`, `D01..D16`) questions, compare:
1. `old_alone`: frozen `hybrid.py` alone with `60.0 s` wall-clock cap and `4 GiB` `RLIMIT_AS`.
2. `peel_cascade`: frozen `peel_solver.py` with a hard `2.0 s` Pass 1 subprocess cutoff (`pass1_timeout_s = 2.0`), falling back immediately on `NO_CERT`, `TIMEOUT`, or error to frozen `hybrid.py` with the remaining wall budget `rem = 60.0 - t_pass1` (`4 GiB` `RLIMIT_AS`).

Independent replay (`verify_peel.py` for Pass 1 hits; `verify_independent.py` for Pass 2 `UNSAT`/`SAT`) ran in a fresh `30.0 s` subprocess outside solver wall accounting.

### Summary (`43` Stratum A questions)

| Metric | `old_alone` | `peel_cascade` | Delta / Verdict |
| --- | ---: | ---: | --- |
| Verified `NO` (`UNSAT`) | `19` (`7` repos) | **`19`** (`7` repos) | `+0 / -0` (`0` losses) |
| Verified `YES` (`SAT`) | `4` | **`4`** | Identical |
| `D07:54` & `D07:55` (`serde`) regressions | `UNSAT` (`18.95 s`, `18.30 s`) | **`UNSAT`** (`19.38 s`, `20.70 s`) | **PASS** (fallback cleanly recovers both) |
| Pass 1 `peel_hit` / Pass 2 `fallback` | — | `15` hits / `28` fallbacks | `22` `fallback_after_no_cert`, `6` `fallback_after_timeout` |
| Total suite solve wall (`43` qs) | `379.113 s` | **`279.629 s`** | **`-99.484 s` (`-26.2%`)** |
| Verified-`NO` solve wall sum (`19` qs) | `180.416 s` | **`76.026 s`** | **`-104.390 s` (`-57.9%`)** |
| Median `NO` solve wall | `7.178 s` | **`0.338 s`** | **`20.80x` paired median `NO` speedup** |
| p90 `NO` solve wall | `18.220 s` | `19.383 s` | `+1.163 s` (from `2 s` fallback cap on `D07`) |
| Median `NO` independent replay | `0.454 s` | **`0.369 s`** | `100%` `replay_ok: true` |
| Median `NO` proof size | `3,723 B` | **`3,025 B`** | Compact |
| Peak process RSS | `795.0 MiB` (`833,597,440 B`) | `763.1 MiB` (`800,116,736 B`) | `-31.9 MiB` |
| Paired speedup across all `43` qs (median) | `1.00x` | `1.03x` | `fallback_after_no_cert` median Pass 1 cost `0.167 s` |

### Certified Outcomes and Timeout Fallbacks (`25` key rows)

All `18` remaining Stratum A questions (`D01:78`, `D04:62..64`, `D06:78`, `D09:78,79`, `D10:70,71`, `D13:75`, `D14:71..73`, `D15:46..48`, `D16:62,63`) finished `NO_CERT` under both arms via `fallback_after_no_cert` with Pass 1 overhead `0.018–1.109 s`.

| Key | Repo (`d`) | `old_alone` | Old Wall | `peel_cascade` | Cascade Path | P1 (`Peel`) | P2 (`Old`) | Total Wall | Speedup |
| --- | --- | --- | ---: | --- | --- | ---: | ---: | ---: | ---: |
| `D01:77` | `httpx` (`2`) | `SAT` | `4.339 s` | `SAT` | `fallback_after_no_cert` | `0.469 s` | `4.695 s` | `5.164 s` | `0.84x` |
| `D02:51` | `fastapi` (`6`) | `UNSAT` | `4.967 s` | `UNSAT` | `peel_hit` | `0.182 s` | — | **`0.182 s`** | `27.29x` |
| `D02:52` | `fastapi` (`6`) | `UNSAT` | `5.277 s` | `UNSAT` | `peel_hit` | `0.201 s` | — | **`0.201 s`** | `26.25x` |
| `D02:53` | `fastapi` (`6`) | `NO_CERT` | `9.131 s` | `NO_CERT` | `fallback_after_timeout` | `2.008 s` | `9.113 s` | `11.121 s` | `0.82x` |
| `D03:62` | `zod` (`7`) | `UNSAT` | `14.099 s` | `UNSAT` | `peel_hit` | `0.295 s` | — | **`0.295 s`** | `47.79x` |
| `D03:63` | `zod` (`7`) | `UNSAT` | `14.224 s` | `UNSAT` | `peel_hit` | `0.403 s` | — | **`0.403 s`** | `35.30x` |
| `D03:64` | `zod` (`7`) | `UNSAT` | `14.302 s` | `UNSAT` | `peel_hit` | `0.361 s` | — | **`0.361 s`** | `39.62x` |
| `D05:81` | `cobra` (`2`) | `UNSAT` | `6.581 s` | `UNSAT` | `peel_hit` | `0.316 s` | — | **`0.316 s`** | `20.83x` |
| `D05:82` | `cobra` (`2`) | `SAT` | `7.184 s` | `SAT` | `fallback_after_no_cert` | `0.363 s` | `7.143 s` | `7.506 s` | `0.96x` |
| `D06:77` | `chi` (`2`) | `SAT` | `3.674 s` | `SAT` | `fallback_after_no_cert` | `0.280 s` | `3.798 s` | `4.077 s` | `0.90x` |
| `D07:53` | `serde` (`10`) | `UNSAT` | `18.220 s` | `UNSAT` | `fallback_after_timeout` | `2.019 s` | `18.789 s` | `20.808 s` | `0.88x` |
| `D07:54` | `serde` (`10`) | `UNSAT` | `18.950 s` | `UNSAT` | `fallback_after_timeout` | `2.014 s` | `17.369 s` | `19.383 s` | `0.98x` |
| `D07:55` | `serde` (`10`) | `UNSAT` | `18.301 s` | `UNSAT` | `fallback_after_timeout` | `2.019 s` | `18.683 s` | `20.702 s` | `0.88x` |
| `D08:68` | `clap` (`13`) | `UNSAT` | `8.069 s` | `UNSAT` | `peel_hit` | `0.755 s` | — | **`0.755 s`** | `10.69x` |
| `D08:69` | `clap` (`13`) | `UNSAT` | `7.977 s` | `UNSAT` | `fallback_after_timeout` | `2.019 s` | `8.148 s` | `10.167 s` | `0.78x` |
| `D08:70` | `clap` (`13`) | `TIMEOUT` | `61.210 s` | `TIMEOUT` | `fallback_after_timeout` | `2.016 s` | `59.236 s` | `61.252 s` | `1.00x` |
| `D09:77` | `yyjson` (`4`) | `UNSAT` | `12.549 s` | `UNSAT` | `peel_hit` | `0.338 s` | — | **`0.338 s`** | `37.13x` |
| `D10:69` | `fmt` (`7`) | `UNSAT` | `7.178 s` | `UNSAT` | `peel_hit` | `0.224 s` | — | **`0.224 s`** | `32.04x` |
| `D11:42` | `fastapi` (`9`) | `UNSAT` | `3.878 s` | `UNSAT` | `peel_hit` | `0.159 s` | — | **`0.159 s`** | `24.39x` |
| `D11:43` | `fastapi` (`9`) | `UNSAT` | `3.834 s` | `UNSAT` | `peel_hit` | `0.209 s` | — | **`0.209 s`** | `18.34x` |
| `D11:44` | `fastapi` (`9`) | `UNSAT` | `4.041 s` | `UNSAT` | `peel_hit` | `0.217 s` | — | **`0.217 s`** | `18.62x` |
| `D12:76` | `cobra` (`3`) | `UNSAT` | `5.470 s` | `UNSAT` | `peel_hit` | `0.418 s` | — | **`0.418 s`** | `13.09x` |
| `D12:77` | `cobra` (`3`) | `UNSAT` | `6.309 s` | `UNSAT` | `peel_hit` | `0.248 s` | — | **`0.248 s`** | `25.44x` |
| `D12:78` | `cobra` (`3`) | `UNSAT` | `6.189 s` | `UNSAT` | `peel_hit` | `0.637 s` | — | **`0.637 s`** | `9.72x` |
| `D13:74` | `chi` (`2`) | `SAT` | `1.788 s` | `SAT` | `fallback_after_no_cert` | `0.122 s` | `1.410 s` | `1.532 s` | `1.17x` |

**Cascade conclusion:** Placing frozen `Peel` with a hard `2.0 s` cap ahead of `Old Six-Bit` eliminates all regressions (`19/19` NO, `4/4` YES, `D07:54,55` pass) and cuts total suite wall time by `26.2%` (`379.11 s -> 279.63 s`) and verified-`NO` solve wall by `57.9%` (`180.42 s -> 76.03 s`), achieving a **`20.80x` median paired `NO` speedup**. As expected from combining two solvers whose underlying leaf certificate is identical (`['stuck']`), the cascade adds runtime speed and preserves all coverage, without closing any new impossibility gaps beyond `Old Six-Bit`.

---

## Experiment A: Exact `160`-Byte Cap Toggle Across All `59` Questions

**Design:** Run frozen `peel_solver.py` under matched `60.0 s` wall-clock cap and `4 GiB` `RLIMIT_AS` on all `59` questions (`43` Stratum A + `16` Stratum B), toggling only the substring length rule between `W2_cap160` (`cap_bytes = 160`) and `W2_uncapped` (`cap_bytes = None`).

### Summary Matrix

| Cohort | Questions | `W2_cap160` `NO`s | `W2_uncapped` `NO`s | `cap160_only` | `both` | `uncapped_only` | `neither` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All `59` (`D01..D16` + `U01..U08`)** | `59` | **`18`** (`6` repos) | **`7`** (`3` repos) | `12` | `6` | `1` (`D07:53`) | `40` |
| Stratum A (`D01..D16`) | `43` | **`16`** (`6` repos) | **`6`** (`3` repos) | `11` | `5` | `1` (`D07:53`) | `26` |
| Stratum B (`U01..U08`) | `16` | **`2`** (`2` repos) | **`1`** (`1` repo) | `1` (`U06:80`) | `1` (`U01:47`) | `0` | `14` |

Note on `D07:53` vs `RESULTS.md`: Under `W2_cap160`, [race_peel_suite.py](race_peel_suite.py) granted a `65 s` outer subprocess timeout around `peel_solver.py`'s soft `60 s` budget, so `D07:53` returned `UNSAT` at `62.673 s` (`17` Stratum A capped `NO`s). Under the strict `60.0 s` outer cutoff in `run_cascade_and_cap_toggle.py`, `W2_cap160` hit `TIMEOUT` at `60.199 s` on `D07:53` (`16` capped `NO`s), whereas `W2_uncapped` proved `UNSAT` on `D07:53` in `28.255 s`.

### All `22` Non-Trivial / Toggled Rows (`UNSAT` or Changed Status)

All other `37` questions (`23` in Stratum A + `14` in Stratum B) finished `NO_CERT` under both `W2_cap160` and `W2_uncapped`.

| Key | Stratum | Repo (`d`) | `W2_cap160` | Cap Wall | Cap Replay | `W2_uncapped` | Uncapped Wall | Uncapped Replay | Transition |
| --- | --- | --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| `D02:51` | `A` | `fastapi` (`6`) | `UNSAT` | `0.140 s` | `0.056 s` | `UNSAT` | `0.076 s` | `0.040 s` | `both` |
| `D02:52` | `A` | `fastapi` (`6`) | `UNSAT` | `0.108 s` | `0.042 s` | `UNSAT` | `0.059 s` | `0.041 s` | `both` |
| `D03:62` | `A` | `zod` (`7`) | `UNSAT` | `0.205 s` | `0.293 s` | `NO_CERT` | `0.186 s` | — | `cap160_only` |
| `D03:63` | `A` | `zod` (`7`) | `UNSAT` | `0.363 s` | `0.423 s` | `NO_CERT` | `0.096 s` | — | `cap160_only` |
| `D03:64` | `A` | `zod` (`7`) | `UNSAT` | `0.207 s` | `0.795 s` | `NO_CERT` | `0.158 s` | — | `cap160_only` |
| `D05:81` | `A` | `cobra` (`2`) | `UNSAT` | `0.293 s` | `0.278 s` | `NO_CERT` | `0.277 s` | — | `cap160_only` |
| `D07:53` | `A` | `serde` (`10`) | `TIMEOUT` | `60.199 s` | — | `UNSAT` | `28.255 s` | `0.071 s` | `TIMEOUT -> UNSAT` |
| `D07:54` | `A` | `serde` (`10`) | `TIMEOUT` | `60.183 s` | — | `TIMEOUT` | `60.214 s` | — | `TIMEOUT -> TIMEOUT` |
| `D07:55` | `A` | `serde` (`10`) | `TIMEOUT` | `60.183 s` | — | `TIMEOUT` | `60.193 s` | — | `TIMEOUT -> TIMEOUT` |
| `D08:68` | `A` | `clap` (`13`) | `UNSAT` | `0.765 s` | `0.264 s` | `NO_CERT` | `0.480 s` | — | `cap160_only` |
| `D08:69` | `A` | `clap` (`13`) | `UNSAT` | `11.386 s` | `5.033 s` | `NO_CERT` | `0.345 s` | — | `cap160_only` |
| `D08:70` | `A` | `clap` (`13`) | `TIMEOUT` | `60.088 s` | — | `NO_CERT` | `0.258 s` | — | `TIMEOUT -> NO_CERT` |
| `D09:77` | `A` | `yyjson` (`4`) | `UNSAT` | `0.199 s` | `0.369 s` | `NO_CERT` | `0.252 s` | — | `cap160_only` |
| `D10:69` | `A` | `fmt` (`7`) | `UNSAT` | `0.125 s` | `0.205 s` | `UNSAT` | `0.087 s` | `0.071 s` | `both` |
| `D11:42` | `A` | `fastapi` (`9`) | `UNSAT` | `0.137 s` | `0.063 s` | `UNSAT` | `0.039 s` | `0.015 s` | `both` |
| `D11:43` | `A` | `fastapi` (`9`) | `UNSAT` | `0.188 s` | `0.070 s` | `UNSAT` | `0.060 s` | `0.016 s` | `both` |
| `D11:44` | `A` | `fastapi` (`9`) | `UNSAT` | `0.344 s` | `0.038 s` | `NO_CERT` | `0.588 s` | — | `cap160_only` |
| `D12:76` | `A` | `cobra` (`3`) | `UNSAT` | `0.341 s` | `0.504 s` | `NO_CERT` | `0.326 s` | — | `cap160_only` |
| `D12:77` | `A` | `cobra` (`3`) | `UNSAT` | `0.332 s` | `0.857 s` | `NO_CERT` | `0.403 s` | — | `cap160_only` |
| `D12:78` | `A` | `cobra` (`3`) | `UNSAT` | `0.352 s` | `0.638 s` | `NO_CERT` | `0.352 s` | — | `cap160_only` |
| `U01:47` | `B` | `fastapi` (`3`) | `UNSAT` | `0.050 s` | `0.052 s` | `UNSAT` | `0.030 s` | `0.039 s` | `both` |
| `U06:80` | `B` | `cobra` (`2`) | `UNSAT` | `0.150 s` | `0.268 s` | `NO_CERT` | `0.206 s` | — | `cap160_only` |

**Cap-toggle conclusion:** Toggling `W2_cap160` vs `W2_uncapped` on identical corpora cleanly separates the two effects behind Stratum B's `1/16` uncapped result:
1. **Stratum B corpus selection (`16` questions):** `14/16` Stratum B questions were already `NO_CERT` under `W2_cap160` (`2/16` capped `NO`s: `U01:47`, `U06:80`), so Stratum B's low count mainly reflects corpus/budget selection rather than the cap alone.
2. **Real `160`-byte cap dependence (`18 -> 7` overall, `16 -> 6` on Stratum A):** Across the `18` `W2_cap160`-certified questions (`All 59`), removing the `160`-byte cap eliminated **`12/18` (`66.7%`)** of certificates (`UNSAT -> NO_CERT` on `zod`, `cobra`, `clap`, `yyjson`, and `fastapi D11:44`), leaving `6` surviving proofs (`D02:51,52`, `D10:69`, `D11:42,43`, `U01:47`) plus `D07:53` (`serde`), which timed out at `60.20 s` capped and proved `UNSAT` in `28.26 s` uncapped.
