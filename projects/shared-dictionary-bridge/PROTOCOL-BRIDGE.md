# Common Bridge Experiment Protocol (`SDB1`, `A08` Six `three.js` Storage Files)

## Purpose
Connect certified shared-dictionary entry-count minima (Six-Bit) and selective byte-range read cost (Selective Access) on one identical corpus under one identical rule set, encoder, wire layout, parsing policy, and compiled C11 decoder—without pretending both optimize the same objective.

## Frozen Corpus & Eligibility Rule
- **Corpus (`A08`):** The six `three.js` Storage files (`10,367` UTF-8 bytes total), materialized verbatim under `raw_a08/` with pinned SHA-256 digests matching `anc/a08.json`.
- **Rule (`W2_cap160`, no-escape, exact reconstruction):**
  - Every dictionary entry is a non-empty substring of the corpus of UTF-8 byte length `<= 160` bytes.
  - Every entry of length `>= 2` Unicode characters occurs in at least `2` distinct files (`W2`).
  - **No-escape rule:** Every file must be spelled purely by concatenating dictionary entries (zero escape tokens, zero raw literal fallbacks).
  - **Formally verified bounds:** Lean 4 (`sixbit-lean-check --raw`) certifies `K <= 71` is impossible (`a08_cap160_71.cert.json`); Lean 4 (`sixbit-lean-check --yes-raw`) independently verifies every evaluated dictionary at its exact entry count `K` directly against `raw_a08/*.js`.

## Frozen Shared Wire Layout (`SDB1`), Encoder, and C11 Decoder
Every arm uses the exact same pipeline:
1. **Parsing policy:** Minimum-token dynamic programming parse over `D`, followed by one pass of minimum canonical Huffman bit-cost DP over `D` (re-computing canonical Huffman lengths once from the resulting corpus token counts).
2. **Selective chunking:** Group consecutive tokens of each file's valid parse into chunks of target size `256` UTF-8 bytes (cutting strictly at token boundaries once cumulative chunk bytes `>= 256`), recording `(u16 raw_start, u32 arc_offset)` per chunk. Because cuts occur strictly at token boundaries, any valid `W2_cap160` no-escape dictionary reconstructs every chunk and arbitrary byte slice exactly with zero escapes.
3. **Wire layout (`SDB1`):**
   - `16`-byte header (`SDB1`, `num_files`, `K`, `dir_len`, `dict_len`, `huff_len`).
   - File directory (`u16 raw_len`, `u16 num_chunks`, followed by `num_chunks` entries of `(u16 raw_start, u32 arc_offset)` + end sentinel).
   - Flat dictionary table (`(K+1)` `u16` offsets + concatenated UTF-8 entry bytes).
   - Canonical Huffman code-length table (`K` bytes).
   - Concatenated chunk payloads (`u16 num_tokens` + canonical Huffman bitstream, byte-padded).
4. **Transport accounting (symmetric gap charging):**
   - **`dense` mode (primary):** Fetches the entire shared preamble (`[0, payload_start)`) in one contiguous read, plus all touched compressed chunks, coalescing spans separated by `<= gap` bytes (`gap in {0, 64}`) and charging all bridged gap bytes symmetrically (`wire_g64 = logical + gap_g64`, `eff_dc = wire_g64 + 64 * reqs_g64`).
   - **`paged` mode (diagnostic):** Fetches header + directory + Huffman table + only the dictionary offset slots and entry byte slices actually referenced by the touched chunks + touched chunks, coalescing with symmetric `gap=64` charging.
5. **Compiled C11 latency (`sdb1_decode.c`, `clang -O3 -std=c11`):**
   - **Cold latency:** Full archive open, header/directory/dictionary/Huffman parse, chunk decode, and byte-slice extraction per session (`CLOCK_MONOTONIC_RAW`, `7` rounds x `32` reps).
   - **Warm latency:** Pre-parsed dictionary/Huffman tables in memory, decoding only the touched chunks and extracting the requested byte slices (`7` rounds x `64` reps).
   - Every decoded held-out slice and every reconstructed full file is SHA-256 verified against `raw_a08/*.js`.

## Frozen Train / Held-Out Read Workload (`workload_freeze.json`)
Generated deterministically (`seed = 20261214`) and SHA-256 frozen **before** fitting any dictionary:
- Disjoint candidate byte-range windows across all 6 files (`128 B` and `256 B` spans partitioned strictly by parity of window index so zero held-out `(file, start, end)` query appears in training).
- **Training/fit split:** `60` sessions (`20` `k=1`, `20` `k=2`, `20` `k=4`) used strictly to select `Min-Alt (72)` and `Read-Opt`.
- **Held-out evaluation split:** `120` unseen sessions (`40` `k=1`, `40` `k=2`, `40` `k=4..6`) used strictly for final scoring.

## Arms Compared
1. **`Min-Exact (K=72)`:** Certified minimum-entry witness (`anc/a08-72.json`).
2. **`Min-Alt (K=72)` (equal-entry control):** Equal-cardinality (`K=72`) `W2_cap160` dictionary selected on the training split to separate entry *choice* from entry *count*.
3. **`Read-Opt-96 (K=96)`**, **`Read-Opt-128 (K=128)`**, **`Read-Opt-Auto (K_opt)`:** Dictionaries grown strictly on the training split under `W2_cap160` to minimize training-split held-out-style `eff_dc` (dense, `gap=64`), stopping automatically when no eligible candidate reduces training `eff_dc`.
