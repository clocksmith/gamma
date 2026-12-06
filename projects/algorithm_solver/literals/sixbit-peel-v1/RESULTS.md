# Results: Six-Bit Peel Matched Disjoint Race (`sixbit-peel-v1`)

**Frozen preregistration:** [PREREGISTRATION-PEEL-V1.md](PREREGISTRATION-PEEL-V1.md) (`gamma@78a4952720fdea5833a20906baac15c451fd26e3`, committed before job 1).
**Host:** `suby` (`Linux x86_64 6.8.0-90-generic`, Python `3.12.3`), `taskset -c 0`, sequential 1-job-at-a-time execution in fresh subprocesses (`4 GiB` `RLIMIT_AS`, `60.0 s` wall, `30.0 s` independent replay).
**Contradictions:** **`0`** across all `59` questions (`43` Stratum A + `16` Stratum B) and `6` `3x/2x` stress runs.

## Gate Verdicts (Unvarnished Preregistered Outcome)

| Preregistered Gate | Criterion | Observed | Verdict |
| --- | --- | --- | --- |
| Soundness | `0` contradictions; `100%` qualification + replay pass | `0` contradictions; PB qual `13/13`, Peel qual `all_passed: true` | **PASS** |
| **Solid Rung 3** (PB bar) | `>= +8` net verified `NO`s over `RoundingSat+VeriPB` across `>= 4` repos | **`+17` net `NO`s** (`17` vs `0`) across **`7` repos** | PASS (PB sub-bar) |
| **Solid Rung 3** (Old Six-Bit bar) | Beat `Old Six-Bit` by `>= +3` net `NO`s OR `>= 10x` median speedup with `0` losses on Old `NO`s | `23.11x` median speedup on `17` shared `NO`s, **but `-2` net `NO`s** (`17` vs `19`, lost `D07:54,55`) | **KILLED (`rung3_solid_pass: false`)** |
| **Narrow Rung 4** (`W2_uncapped` + Stress) | Rung 3 passes; `>= 5` uncapped `NO`s across `>= 3` repos where PB & Old fail; `>= 4/6` `180 s / 8 GiB` stress uncertified | Rung 3 failed; only **`1` uncapped `NO`** (`U01:47` `fastapi`, `< 5` across `>= 3` repos); `6/6` stress uncertified | **KILLED (`rung4_narrow_pass: false`)** |

## Summary Tables

### Stratum A (`W2_cap160`, 43 questions across 10 repositories / 5 languages)

| Arm | Verified `NO` | Verified `NO` Repos | Verified `YES` | Median `NO` Wall | p90 `NO` Wall | Median Replay | Median Proof | Median / Max RSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sixbit_peel` | 17 | 7 (`clap,cobra,fastapi,fmt,serde,yyjson,zod`) | 0 | **0.363 s** | **0.685 s** | 0.319 s | 2,507 B | 72.1 / 1,893.6 MiB |
| `old_sixbit` | **19** | 7 (`clap,cobra,fastapi,fmt,serde,yyjson,zod`) | 4 | 7.231 s | 15.839 s | 0.449 s | 3,438 B | 221.7 / 2,539.0 MiB |
| `roundingsat_veripb` | 0 | 0 | **10** | — | — | — | — | 1,780.5 / 3,650.8 MiB |

### Stratum B (`W2_uncapped`, 16 questions across 8 disjoint repositories)

| Arm | Verified `NO` | Verified `YES` | Median `NO` Wall | Median Replay | Proof Size | Median / Max RSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `sixbit_peel` | **1** (`U01:47` `fastapi`) | 0 | 0.028 s | 0.037 s | 995 B | 71.1 / 89.1 MiB |
| `old_sixbit` | unsupported | — | — | — | — | — |
| `roundingsat_veripb` | 0 | **4** (`U02:71,72`, `U04:67,68`) | — | — | — | 1,386.9 / 2,496.9 MiB |

### `3x/2x` Stress Control (`RoundingSat + VeriPB 3.0.2` at `180 s` wall / `8 GiB` `RLIMIT_AS`)

All `6/6` sampled wins (`<= 0.4 s` by `sixbit_peel`) remained uncertified under `3x` time and `2x` RAM:
- `D02:51` (`A_cap160`, `fastapi`): `TIMEOUT` at `180.41 s` (`226,170` vars, `177.1 MB` `.pbp`, `3.40 GiB` RSS; Peel `0.15 s`)
- `D02:52` (`A_cap160`, `fastapi`): `TIMEOUT` at `180.28 s` (`226,170` vars, `342.3 MB` `.pbp`, `2.73 GiB` RSS; Peel `0.11 s`)
- `D03:62` (`A_cap160`, `zod`): `TIMEOUT` at `180.40 s` (`1,407,187` vars, `240.5 MB` `.pbp`, `3.64 GiB` RSS; Peel `0.36 s`)
- `U01:47` (`B_uncapped`, `fastapi`): `TIMEOUT` at `180.20 s` (`170,003` vars, `97.5 MB` `.pbp`, `1.51 GiB` RSS; Peel `0.03 s`)
- `D03:63` (`A_cap160`, `zod`): `TIMEOUT` at `180.53 s` (`1,407,187` vars, `263.6 MB` `.pbp`, `5.49 GiB` RSS; Peel `0.33 s`)
- `D03:64` (`A_cap160`, `zod`): `ERROR_RC_-6` at `130.12 s` (`1,407,187` vars, `593.0 MB` `.pbp`, `7.28 GiB` RSS; Peel `0.21 s`)

## Root-Cause Postmortem of Both Kills

1. **Why `Six-Bit Peel` lost `-2` (`D07:54,55`) against `Old Six-Bit`:** All `17` `sixbit_peel` Stratum A certificates closed with `['stuck']` leaves (identical tree power to `Old Six-Bit`, `+0` new gaps closed). On `D07` (`serde`, `d=10`), `peel_solver.py`'s pure-Python finite-field loop during branch expansion exceeded `60 s` (`D07:53` finished at `62.67 s`, `D07:54,55` hit `OUTER_TIMEOUT`), whereas `Old Six-Bit`'s vectorized NumPy `_tids_in_space` solved `D07:53,54,55` in `15.84–17.99 s`. Thus `Six-Bit Peel` delivered a real `23.1x` setup/certification speedup on 17 cases, not a general capability advance over `Old Six-Bit`.
2. **Why `W2_uncapped` (`U01..U08`) yielded only `1/16` verified `NO`s:** Under `W2_uncapped`, `Six-Bit Peel` checked all 16 questions in `0.02–0.39 s` and proved `NO` on `U01:47`, while `RoundingSat` proved `SAT` at `budget = r` on `U02` and `U04`. Removing the 160-byte cap lets longer shared phrases cover free occurrences with zero extra defect dimensions, leaving almost no uncovered positions to branch on — confirming that the `160`-byte cap is structurally necessary for the defect-tree impossibility capability across typical source code.

## Follow-Up: Cascade and Exact 160-Byte Cap Toggle

For the matched follow-up experiments run on `suby` with zero solver edits (`peel_solver.py`, `verify_peel.py`, `../hybrid.py`, `../verify_independent.py` unchanged), see [CASCADE-AND-CAP-TOGGLE.md](CASCADE-AND-CAP-TOGGLE.md):

- **Experiment B (`Peel(2.0 s) -> Old Six-Bit` cascade vs `Old Six-Bit` alone, `43` Stratum A questions, `60.0 s` / `4 GiB` matched budget, [cascade-receipt.json](cascade-receipt.json)):** `19/19` verified `NO`, `4/4` verified `YES`, `0` contradictions, `D07:54` and `D07:55` regressions both **PASS**, `15/19` `peel_hit`, `28` fallbacks (`22` `NO_CERT`, `6` timeout), total suite solve wall reduced `379.11 s -> 279.63 s` (`-26.2%`), verified-`NO` solve wall sum reduced `180.42 s -> 76.03 s` (`-57.9%`), **`20.80x` paired median `NO` speedup** (`7.18 s -> 0.34 s`).
- **Experiment A (`W2_cap160` vs `W2_uncapped` toggle on identical `59` questions under strict `60.0 s` / `4 GiB`, [cap-toggle-receipt.json](cap-toggle-receipt.json)):** `18` -> `7` verified `NO`s overall (`16` -> `6` on Stratum A; `2` -> `1` on Stratum B). Removing the `160`-byte cap invalidated `12/18` (`66.7%`) of `W2_cap160` certificates (`UNSAT -> NO_CERT`) while `D07:53` flipped `TIMEOUT -> UNSAT` (`28.255 s`), isolating Stratum B corpus selection (`14/16` already `NO_CERT` capped) from the genuine `160`-byte cap effect (`11/16` Stratum A capped `NO`s vanish uncapped).
- Runner: [run_cascade_and_cap_toggle.py](run_cascade_and_cap_toggle.py); incremental log: [cascade-cap-toggle.jsonl](cascade-cap-toggle.jsonl).
