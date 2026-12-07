# Pre-Registration: BITS Compute-Matched Small-LM Reversal (`lm-reversal-v1`)

Written and frozen before running any LM training or evaluation.

## 1. Scientific Question

In `bits-three-objectives`, under exact minimum-token parsing on CodeNet (`objective-holdout-v1`, `closure-holdout-v1`), **open token gain** (`token`) uses `12.3%` fewer tokens than **BPE** (`bpe`) on unseen CodeNet problems at `84` learned fragments (`K256`), reverses to `+7.7%` more tokens at `3,924` learned fragments (`K4096`), and loses at both budgets on unseen repositories. Restricting additions to pairs (`closed`) removes the `K4096` token-count deficit.

This experiment tests whether that **token-count reversal translates to downstream neural language modeling under equal wall-clock compute and identical raw training bytes**:
1. Does `token-K256`'s `-12.3%` fewer tokens produce **lower** held-out lossless bits per byte (BPB) than `bpe-K256` on CodeNet, or does BPE stay competitive / better?
2. Does `token-K4096`'s `+7.7%` token-count penalty carry through into **worse** held-out BPB than `bpe-K4096` (and does `closed-K4096` close the gap)?
3. How do downstream Python line-completion accuracy, AST syntax validity, normalized edit similarity, and byte generation throughput rank across arms?

## 2. Frozen Arms & Tokenization

All vocabularies are loaded unmodified from frozen receipts:
- `bpe-K256`, `token-K256`, `bpe-K4096`, `token-K4096` (`../objective-holdout-v1/frozen/<arm>.boh`).
- `closed-K4096` (`../closure-holdout-v1/frozen/dictionaries.json`, key `closed-K4096`).

Every file is converted into exact minimum-token sequences via `bits_oh.parse_tokens` (exact shortest-path DP with shortest-first tie breaking) followed by `EOF`. Prior to training, `prepare_tokens.py` asserts that `codenet-fresh` token totals reproduce the paper's `K256` (`~ -12.3%`) and `K4096` (`~ +7.7%`) ratios.

## 3. Data Splits

- **Train corpus (identical raw bytes across all arms):** `../scaling-v1/sets/catalogue-train.json` (`4,538` Python and JavaScript files, `3.693 MB`), shuffled deterministically per seed in fixed `256`-token chunks separated by `EOF` (`BOS/EOS` delimiter).
- **Dev monitor:** `../scaling-v1/sets/catalogue-dev.json` (`400` files, `0.299 MB`).
- **Held-out lossless BPB suites (6 suites, evaluated cleanly on every run):**
  1. `codenet-fresh` (`400` files, `255.5 KB`)
  2. `codenet-fresh2` (`400` files, `243.5 KB`)
  3. `project-express` (`120` files, `176.7 KB`)
  4. `project-python` (`200` files, `382.4 KB`)
  5. `project-javascript` (`200` files, `203.3 KB`)
  6. `catalogue-test` (`1,200` files, `969 KB`)

## 4. Lossless Bits-Per-Byte (BPB) Accounting

To compare vocabularies fairly on the **exact raw bytes**, every `ESC` token pays an explicit `8.0`-bit raw byte penalty (matching `bits_oh.py`):
`lossless_bpb = (sum_tokens(-log2 P(t_i | t_<i)) + 8.0 * num_esc) / total_raw_bytes`.
Each evaluation reports `lossless_bpb`, `nll_bits_per_token`, `tokens_per_byte`, and `esc_rate`.

## 5. Matched Architecture & Compute Protocol

- **Architecture:** Pre-LN causal Transformer (`seq_len = 128`, `d_model = 128`, `n_layer = 4`, `n_head = 4`, `d_ff = 512`, learned positional embeddings, weight-tied output head, AdamW `lr = 1e-3 -> 1e-4` with 30-step linear warmup and elapsed-wall cosine decay, weight decay `0.01`, `batch_size = 32`, `float32`).
- **Seeds & serialization:** `2` seeds (`42`, `43`) per arm (`5 arms x 2 seeds = 10 runs`), run strictly sequentially on Apple MPS with `torch.mps.synchronize()` timers.
- **Equal-compute & equal-step reporting:** Set one fixed wall-clock training budget `wall_budget_s = 30.0` per run (`~5` minutes total training across 10 runs, with evaluation excluded from the wall budget) AND evaluate an equal-step snapshot (`eq_step = 300`) inside each run so both equal-wall-clock and equal-optimizer-step results are reported side-by-side.

## 6. Downstream Python Completion Benchmark (`200` Prompts)

- Deterministically select `100` `.py` files from `codenet-fresh` + `100` `.py` files from `project-python`.
- Each file is split immediately before its last non-empty, non-comment code line having at least `128` bytes of prefix.
- Greedy-decode from `[EOF] + parse_tokens(prefix)` up to `\n` or `96` decoded bytes; decode `ESC` to `?` (unrecoverable raw byte).
- Report: (1) exact stripped line match `%`, (2) full-file `ast.parse` syntax-valid `%`, (3) mean `SequenceMatcher` character similarity, and (4) greedy generation `bytes/sec` and `tokens/sec`.
