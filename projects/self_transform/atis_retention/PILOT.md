North-star link: [G3](../README.md#g3-learning) asks whether dropping lessons that proved harmful beats ordinary example retrieval at matched feedback and full cost on new requests.
Headroom check: [PLAN.md](PLAN.md) passed its first look (`D = 34` on the 9/10 bank; `71` of `280` clean dev prompts contained an example seen `>= 2` times). With the full 4,347-example train bank and the same 39 dropped rows ([dfull.py](dfull.py), `258fce8c`), **33 of 280** clean dev prompts differ (all 33 also in text). Stock Inkling has not run yet.

# Pilot plan: ATIS lesson retention on stock Inkling (G3)

**Status: priced with real Inkling tokens; frozen before any model run or dev draw.** Both arms use the full `4,347`-question ATIS train bank and the same `nearest3` retriever fitted on all `4,347` examples; the retention arm masks only the `39` rows dropped by the train-only verifier pass (`obs >= 2` and `wrong > right`, no refit).

## 1. Runner reuse and exact changes from `intents/`

We reuse the tested CPU runner from [intents/](../intents/SCREEN.md) (greedy decoding at effort `0.2`, `once` arm with answer opened so no thought can start, clean state per request, 12 parallel lanes, 50 GB `MemoryMax`, 80 GB start gate / 30 GB watchdog, identical 21 reader hashes in [RETENTION-PINS.sha256](RETENTION-PINS.sha256)). Targeted changes in [sql_read.py](sql_read.py) and [sql_read.sh](sql_read.sh):

1. **Keep `once` arm only:** drops `thought` and `states` arms (`opened = True`, `thought_cap = 0`).
2. **Raise `WINDOW` (`3072 -> 5120`) and `ANSWER` (`8 -> 1280`):** leaves `3,833` prompt tokens (`5120 - 1280 - 7`) for schema, three solved SQL examples, and target question. `sql_read.sh` takes `SECONDS_LEFT` from the single `3,600`-second clock (no fixed `60m` override); `sql_read` is added to the mutual-exclusion `pgrep` list.
3. **Fixed opening and separate warm-up shelf:** requires `--opening N` (from preflight over all 66 prompts, never recomputed from a stage's selected prompts), writes `fixed_opening` to `receipt.json`, runs `shared.warm()` on a separate thrown-away `Shelf`, and answers on a fresh `Shelf` locked to `--opening N`.
4. **Preflight and pricing in `count` mode:** `--preflight` verifies all 66 paired dev prompts before the draw (33 pairs differing in tokens, 0 prompts over `3,833`, common opening length); `--sql-lengths` measures real Inkling-tokenizer train `sql[0]` lengths without loading weights.

## 2. Prompt and reading with a kept opening

[prompt.txt](prompt.txt) puts one fixed opening first across every prompt: one instruction, the compact `table(col1, col2, ...)` schema read read-only from `atis.sqlite`, and `"Solved examples (most similar first):"`. Then follow three solved train `(Question, rendered sql[0])` examples in ranked order (`1, 2, 3`), the target question, and `"Output one SQL query and nothing else."`

All requests are **read with a kept opening** (`shared.py`), locked to the single token length common to all 66 prompts from preflight. The warm-up parity check (`shared.warm()`) runs on its own `Shelf`, which is thrown away afterwards, and the answers run on a fresh `Shelf` with the fixed opening (charging the second opening reading, about `34 s`). Because the warm-up check covers one prompt, it is no proof that a full reading would give the same answers; both arms are read the exact same way.

## 3. Real Inkling tokenizer counts and schedule (`pilot12`, then `rest21`)

Real token counts measured on Jupiter via `sql_read.sh count once pricing24.jsonl train_sql0.jsonl` (exit 0, no model weights loaded):

| Measure (real Inkling tokenizer, train prompts + `4,347` train `sql[0]`) | Count |
| --- | ---: |
| Shared opening (`read_once`, schema + instruction) | 716 tokens |
| Per-prompt suffix (`read_alone`, mean / longest total prompt) | 716 / 2,358 tokens |
| Train `sql[0]` written length (mean / p99 / max) | 275 / 1,004 / 1,900 tokens |
| Train `sql[0]` exceeding `ANSWER = 1,280` | 8 of 4,347 (0.18%) |
| 24 answers (12 pairs), at `0.118 s/tok` / `0.172 s/tok` | 50.3 min / 71.7 min |
| 66 answers (33 pairs), at `0.118 s/tok` | 132 min (over 60 min) |

**Schedule locked to `pilot12`, then `rest21`, on ONE `3,600`-second clock:** Because 66 answers take `132 min`, we do not run all 33 pairs at once. The latest run of this form ([intents/SCREEN.md](../intents/SCREEN.md), `once`, 32 requests) measured `453 s` for `4,319` read + `64` written (`0.103 s/tok`, and `0.118 s/tok` in 4-lane practice). With **2 practice requests** (not 4), learning (`26 s`), prompt making, preflight, both starts, the second opening reading (`~34 s`), `24` graded answers, and `60 s` reserved for marking, total wall time is **`51 to 57 minutes`**. Everything runs on **one `3,600`-second clock**: [sql_read.sh](sql_read.sh) takes `SECONDS_LEFT` (keeping `60 s` for marking) rather than a fixed 60-minute timer.

## 4. Preflight, drawn-prompt clock check, practice, and locking

1. **Token preflight before draw (no model load):** Host builds `preflight66.jsonl` (`make_prompts.py preflight`) and runs `sql_read.sh preflight once preflight66.jsonl`. It prints how many pairs differ in tokens, how many prompts exceed `3,833`, and the common opening length `OPENING` across all 66. If fewer than 33 pairs differ or any prompt exceeds `3,833`: **stop**, and fix the rule again for that size.
2. **Host draw, private arm mixing, and drawn-prompt pricing:** The public draw seed stays **`20261229`** (`pilot12` draws 12 of the 33; `rest21` takes the remaining 21). Arm mixing uses a second seed from a **private host file** (`--mix-seed-file`); its SHA-256 goes into the summary before prompts exist. Immediately after the draw, price the actual drawn prompts by their real token lengths at `0.118 s/tok` (`sql_read.sh count once questions.jsonl train_sql0.jsonl`, charging `~34 s` for the second opening read and keeping `60 s` for marking). If they do not fit in what is left on the `3,600`-second clock, **drop the 2-request practice first**; if they still do not fit, **the pilot ends without a run**. Never shorten one arm and never replace a pair.
3. **Practice on train only (only if it fits on the clock, after host clears Jupiter):** Run **2** train verifier prompts (`make_prompts.py practice` -> `practice.jsonl`, the first two of the original four) with `OPENING` to check **format only** (not speed). Only a format fault may adjust [prompt.txt](prompt.txt) (once, re-tested once); wrong SQL changes nothing.
4. **Digest locks:** Both `make_prompts.py` and [mark.py](mark.py) lock `questions.jsonl`, `key.json`, `receipt.json`, and `answers.jsonl` by SHA-256, check `fixed_opening`, and require `280` clean dev, `33` changed, `39` dropped, `4,347` in the full bank, `12` or `21` pairs, and identical batch/model settings in both stages.

## 5. Stop rule (fixed before any dev prompt or model run)

- **Stage 1 (`12` pairs drawn once from the `33`, public seed `20261229`):** Let `net = retained_only_right - baseline_only_right` (questions right only with retention minus questions right only without it).
  - **`net <= 0`: STOP.** If the `33` truly hold a net gain of `14` or more, the chance of stopping wrongly here is **`0.0365`** (worst mix: `24` repairs and `9` losses).
  - **`net >= 1`:** earns **only** Stage 2 (the remaining `21` pairs, `--mode rest21`), asked the same way with the same `OPENING` and batch settings. All `33` pairs combined then need **`net >= 14`** (`5%` of `280`); below `14` it ends.
- **Strict execution marking:** One look, no retries, no replaced questions. Every truncated (`not ended`), empty, non-read (`PRAGMA`/`CREATE`/`ATTACH`, reported in `not_a_read`), errored (multi-statement, NUL byte, or prose around SQL), or 30M-capped answer counts as **wrong** and is reported apart per arm (`truncated`, `empty_answer`, `not_a_read`, `sql_error`, `capped`, `wrong_rows`). Reference SQL always fails closed.
- **Single-clock cutoff and machine stops:** A run cut by the `3,600`-second clock is **not marked and ends the pilot**. A stop by the machine (memory watchdog or another job) is also not marked and does **not** reset the clock (no automatic restart allowance).

## 6. Scope and limits

- **Scope of a miss:** A miss ends **this way of judging lessons (by a program's rebinding) on this set**. It does not end the idea of dropping lessons in general.
- **Paired-difference scope:** Identical prompts on the other `247` clean dev questions settle the **difference** between arms on the `280`, not either arm's absolute score.
- **Rival-selection caveat:** In [PLAN.md](PLAN.md), the choice of rival looked only at the top-1 example, so `nearest3` and `diverse3` tied by construction (`176 / 270`); a pass here earns a comparison against the other ordinary choices (`diverse3`, `bm25`, `tfidf_logreg`), not a claim over them.
- **Matched conditions:** Both arms share identical greedy decoding, clean state per request, fixed kept opening, output limit (`1,280`), prompt template, and SQLite execution marking.

## 7. Preflight and draw price (added after launch, before marking)

*Added after launch, before marking. Sections 1 to 6 are as frozen at `945ab4fdf`, before the launch.*

- **Preflight (`preflight66.jsonl`):** `33` of `33` pairs differ in tokens, `0` prompts exceed the `3,833`-token limit, longest prompt is `2,039` tokens, and the common fixed opening across all `66` prompts is **`716`** tokens.
- **Drawn 12 pairs (`pilot12`, seed `20261229`):** forecast at **`3,221 s`**, from the measured prompt lengths and the mean length of a training answer; the 2-request practice did not fit in the remaining `3,600`-second clock and was dropped by Section 4.2. The graded run started at `21:55:56Z` with `3,460 s` left on the clock.
- **Published before any answer was marked.** SHA-256 locks: the drawn questions `c1a812a97fef2a25282e9c037203a3ab32d7228ce08ed3e301cebabcb9128835`, and the host's private summary with the locks of the key and the mixing seed `dba7ad3685da44b43fd6359f5eee360f52612d9adb366424a30fb1fdca35cb51`. The questions, the key and the seed stay private.
- The host marks with the scripts as frozen at `945ab4fdf` (`mark.py` `92354ed3`, `retention.py` `93fbe273`). In the published `retention.py` one comment is reworded, so its hash differs. That commit and the later wording commit are folded into this one.
