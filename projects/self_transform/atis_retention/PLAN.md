North-star link: [G3](../README.md#g3-learning) asks whether choosing verified lessons to retain improves future answers beyond ordinary example retrieval at matched feedback and full cost.
Headroom check: On the 280 ATIS dev questions whose SQL references agree and return rows, the reviewer's frozen [rival.py](../atis_supply/rival.py) misses 97 (183 right). Its nearest single example holds the right first query in 2 of the 97 and its nearest three in 22, while 70 of the 97 have the right template group in train (and in 31 all three retrieved examples come from one group). No model runs in this Step 0 check.

# Plan: ATIS lesson-retention first look (G3)

**Status: preregistered rule before first look.** Zero model runs, zero training, zero GPU, zero downloads. Designed by the reviewer; built and tested on train only by the author; run once on dev by the host. Reuses [rival.py](../atis_supply/rival.py) (`ec45a661`) directly with no new SQL parser.

## 1. Fixed inputs and train-only verifier split

- **Inputs (fail-closed SHA-256 verified in [retention.py](retention.py)):**
  - `atis.train.json`: `f81f7c5eec6adde8ad7c5d79ecc79b9589e80e26573eabe239d1b41a71f00e36` (`4,347` train questions).
  - `atis.dev.json` (held privately by the host): `fc61d41f6a31fc23aef9456fe3e8a56af54a4003a1ef29b2ef5db0bc8ee1cdd8` (optional `--dev-sha256` pin).
  - `atis.sqlite`: `6cf29523bf21199282faaba386ff4e571d61cae6d2d60f1cdd10a5f53437c141` (read-only immutable, `query_only=ON`, `trusted_schema=OFF`, 30M SQLite instruction cap).
- **Bank and verifier (train file only):** Using `rival.rows(train, "train")`, every tenth question (`[::10]`, `435` questions) forms the **verifier**; the remaining `3,912` questions form the **bank**. No Inkling answers are used.
- **Clean evaluation subset:** Both verifier scoring/retention and dev first-look counting use only questions whose SQL references all execute without hitting the cap, return non-empty rows, and agree on the exact same row set (`280` questions on dev).

## 2. Four ordinary retrieval choices (fitted on bank only)

All four rankers see only plain lowercased question text (`rival.plain`) and select three bank examples in ranked order:

1. **`nearest3`:** the reviewer's frozen nearest three (`nearest117.py`, `61768018`) -- delexicalized 1-to-3-gram IDF similarity with `0.55` slot-signature mismatch penalty.
2. **`diverse3`:** Same `nearest117.py` score, taking the highest-ranked example from three different template groups.
3. **`bm25`:** Standard Okapi BM25 (`k1 = 1.5`, `b = 0.75`) over plain lowercased bank question tokens.
4. **`tfidf_logreg`:** Supervised L2 logistic classifier (`C = 4.0`, `liblinear`) on TF-IDF unigrams+bigrams ranking three distinct first-query SQL templates, taking the nearest bank example (by TF-IDF cosine similarity) of each.

**Rival choice:** Evaluate each ranker's top-1 example (rebound via `rival.py`'s slot transfer and executed on `atis.sqlite`) on all clean verifier questions. Take the single ranker right most often as **the rival**; break ties in the fixed order `nearest3 -> diverse3 -> bm25 -> tfidf_logreg`.

## 3. Retention rule (fixed threshold; no refit)

For each clean verifier question, rebind and run each of the chosen rival's three retrieved bank examples on its own against `atis.sqlite`. Count `right` and `wrong` per bank example; leave interrupted (`cap`) executions out of both counts. Drop a bank example iff it has **at least 2 observations and strictly more wrong than right** (`obs >= 2` and `wrong > right`). Keep all unseen (`obs = 0`), once-seen (`obs = 1`), and tied/winning (`right >= wrong`) examples. Do **not** refit weights or try other thresholds; when building a retained prompt, skip dropped examples in the same ranked list so the next undropped example takes the place.

## 4. First-look gate (`D`), scope of stop, and dev-look ledger

- **First look on dev:** Among the `280` clean dev questions, count `D` = how many receive a different 3-example prompt after dropping (same three bank examples in the same order = same prompt).
- **Stop rule (fixed before seeing `D`):** `D < 14` ends the check with no model run (`STOP_UNDER_14_CHANGED_PROMPTS`). `D >= 14` earns only a later plan asking stock Inkling at most 12 changed pairs once within one hour.
- **Scope of stop:** `D < 14` ends **this retention rule on this set only**; it says nothing about keeping or dropping lessons in general. To separate coverage from rule activity, the script also prints bank examples seen `0`, `1`, `2`, and `3+` times, how many clean dev prompts contain any example seen `>= 2` times (if `< 14`, coverage alone ended the design; if `>= 14` while `D < 14`, the rule itself rarely acts), examples dropped, and wall/processor time (budget `<= 120 s` on CPU).
- **Dev-look ledger:** The host has run about ten totals-only counts on ATIS dev prior to this first look, and [dfull.py](dfull.py) (`258fce8c`) adds one more totals-only count (`D = 33` on the full 4,347-example bank, all 33 differing in text, after `D = 34` here). No ATIS text, SQL, keys, or per-item outputs are printed or committed.
- **Verification:** [test_retention.py](test_retention.py) verifies all four rankers, tie-breaking, exact `nearest117` parity, retention dropping/skipping without refit, interrupted-check exclusion, fail-closed SHA-256 checks, zero `assert` statements (AST check), and zero data leakage on synthetic SQLite data under `-B` and `-B -O`.
