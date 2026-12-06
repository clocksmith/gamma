# Preregistration: Six-Bit Peel (Solid Rung 3 & Narrow Rung 4 Disjoint Race)

Date frozen: 2026-12-06 (UTC) — committed to `gamma` `origin/main` **before** launching job 1 on `suby`.

## 1. Mechanism Under Test (`Six-Bit Peel`, `bits-peel-certificate/v1`)

1. **`O(m^2)` Prefix-Run Algebraic Compression:** Replaces quadratic substring enumeration and fragment-count limits with Suffix-Array + Kasai LCP longest shared lengths and prefix weighted finite-field vectors `P[k] = sum_{t<k} b^t * phi(b[t]) mod p` compressed across runs of identical `P[k]`. Supports both `W2_cap160` (`<= 160` UTF-8 bytes) and `W2_uncapped` (`no byte cap`) uniformly.
2. **Untrusted 2-Ply Lookahead Branch Ordering + DAG Memoization:** Ranks candidate stuck positions by deduplicated `frozenset(child_spaces)` and 2-ply lookahead `(nonstuck_children, sum_child_min_q, root_q)` without enlarging or complicating the verifier (`verify_peel.py` validates only completeness of children against all legal covers).
3. **Recursive Subspace Peeling (`peel_branch` / `peel_dual`):** At any non-stuck zero-spare outer subspace `Phi` (`D <= E(Phi)`), partitions any remaining dictionary `D` into `D_in` (using only `S_in = {c : phi(c) in Phi}`) and `D_out` (`e` touching `S_out = Sigma \ S_in`). Since `D_in` spells `B_in` (all blocks free of `S_out`), a secondary finite-field kernel on `(B_in, S_in)` yields `|D_in| >= r_in + dim(Phi_in(D_in))`, while `D_out` is lower-bounded by pairwise-unco-coverable forced occurrence packings `I_out` checked via exact SHA/blake2b + string verification.

## 2. Frozen Strictly Repository-Disjoint Suite (`instances-disjoint.json`)

- **Zero overlap:** `0` file SHA-256 overlap against all `801` files in prior panels (`instances-a.json`, `instances-hard.json`, `instances-ordinary.json`, `instances-heldout.json`), and `0` repository overlap against all 26 prior repositories.
- **12 fresh pinned repositories across 5 languages** (`encode/httpx`, `pallets/flask`, `fastapi/fastapi` [Python]; `colinhacks/zod`, `preactjs/preact`, `pmndrs/zustand` [TypeScript]; `spf13/cobra`, `go-chi/chi` [Go]; `serde-rs/serde`, `clap-rs/clap` [Rust]; `ibireme/yyjson`, `fmtlib/fmt` [C/C++]).
- Extracted purely by structural invariants (`d = |Sigma| - r >= 2`, `3..6` files, UTF-8 size window; **no solver or prover executed during selection**).
- **Stratum A (`W2_cap160`):** `16` corpora (`D01..D16`) across `10` distinct repositories and all `5` languages, budgets `{r, r+1, r+2} ∩ [1, |Sigma|-1]` = **`43` budget questions**.
- **Stratum B (`W2_uncapped`):** `8` disjoint-file corpora (`U01..U08`) across `8` distinct repositories, budgets `{r, r+1} ∩ [1, |Sigma|-1]` = **`16` budget questions**.

## 3. Matched Host, Resource Caps & Comparators

- **Host:** `suby` (`Linux x86_64`), single core pinned via `taskset -c 0`, sequential execution (1 job at a time), fresh subprocess per `(arm, corpus, budget)` so `RLIMIT_AS` (`4 GiB`) and `ru_maxrss` are strictly isolated.
- **Limits:** `60.0 s` wall-clock including preprocessing / model build and certificate output; `30.0 s` independent replay.
- **Arms:**
  1. `sixbit_peel`: `peel_solver.py` (`start_level = max_level = K - r`) + standalone pure-Python `verify_peel.py`. Scored on all `59` questions (`43` Stratum A + `16` Stratum B).
  2. `old_sixbit`: frozen `capacity-hybrid-certificate-v1/hybrid.py` (`solve_hybrid_certificate`, `start_level = max_level = K - r, max_depth=2`) + `verify_independent.py` on Stratum A (`43` questions); explicitly `unsupported_uncapped` on Stratum B (hardcoded 160-byte cap).
  3. `roundingsat_veripb`: independently implemented qualified W2 OPB path-flow encoder (`pb_w2_peel_race.py`, supporting both `cap=160` and `cap=None`) + `RoundingSat (d4edbf7) --proof-log` + `VeriPB 3.0.2`. Scored on all `59` questions (`43` Stratum A + `16` Stratum B).
  4. `roundingsat_veripb_3x_stress`: deterministic sample of `6` wins (`<= 10 s` verified `NO` by `sixbit_peel` and failed by `roundingsat_veripb` at `60 s / 4 GiB`, balancing Stratum A & B where available) re-run under **`180.0 s` wall / `8 GiB` `RLIMIT_AS`**.

## 4. Preregistered Pass & Kill Criteria

- **Soundness Kill (immediate abort):** `contradictions > 0` (verified `YES` witness at `<= K` and verified `NO` proof at `>= K` on the same `(corpus, rule)`), OR any replay/qualification failure.
- **Solid Rung 3 Pass (`W2_cap160`, Stratum A, 43 questions):**
  1. `0` contradictions across all arms.
  2. `sixbit_peel` emits `>= +8` net independently verified `NO`s over `roundingsat_veripb` across `>= 4` distinct repositories.
  3. `sixbit_peel` beats `old_sixbit` by **either** `>= +3` net independently verified `NO`s **or** `>= 10x` median end-to-end speedup (across matched verified `NO`s and shared Stratum A `no` questions) with `0` losses on `old_sixbit`'s verified `NO`s.
  *Kill rule:* if any of 1–3 fails, **Solid Rung 3 is KILLED**.
- **Narrow Rung 4 Pass (`W2_uncapped`, Stratum B, 16 questions + `3x/2x` stress):**
  1. Solid Rung 3 passes.
  2. On Stratum B (`W2_uncapped`, 16 questions), `sixbit_peel` delivers `>= 5` independently verified `NO`s across `>= 3` distinct repositories where both `roundingsat_veripb` and `old_sixbit` fail, with median `verify_peel.py` replay time `< 1.0 s` and median proof size `< 50 KB`.
  3. On the `6` sampled wins (`<= 10 s` by `sixbit_peel`), `roundingsat_veripb_3x_stress` (`180 s / 8 GiB`) still leaves `>= 4/6` uncertified.
  *Kill rule:* if any of 1–3 fails, **Narrow Rung 4 is KILLED**.
