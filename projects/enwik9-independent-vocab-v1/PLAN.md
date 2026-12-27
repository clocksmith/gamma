North star: lowest complete lossless cost of enwik9-style text. This screen asks whether two separately built representation spaces, joined by a defined mapping, code better than either space alone.
Headroom: A2_22 (gamma dcc5db4d7) codes tune [2M,3M) in 270,426 B cold (2.163 bpb) and 250,308 B warm (2.002 bpb), for T 1,901,125 and 1,760,299. The bars are 99% of those, 1,882,113 and 1,742,696. With 16 KiB of source and 24 KiB of assets, an arm needs P <= 263,003 cold (2.104 bpb, -2.7%) and 243,086 warm (1.945 bpb, -2.9%).

# T5 independent vocabularies, Stage 1 fail-fast screen (5A draft r3, for 5C and 5B review)

r3 changes from r2 (375bd239..., which 5C passed in m_my5862dreca3a1fc234e): one accounting clarification, from 5B m_my5893ped0333122c675. The charged region bytes travel in the stream after the header, so P excludes them, and assets charge them exactly once. No number, arm or test changes.


r2 changes from r1 (2b580d8e...), from 5C review m_my581tye6777ee099019:
- Assets are charged as raw wire bytes. The xz size is an informational column only, so the decoders have no xz dependency (BLOCK-1).
- Only branching nodes (m >= 2) get a number u, so u <= B - 1 < 2^16 (BLOCK-2a).
- M3's preorder wire format and its rejection rules are pinned (BLOCK-2b).
- The TC warm state continues across the train boundary, which is asserted to be a token boundary. The T2 lookup needs pos >= 3 (BLOCK-2c).
- The M4 exchange step is pinned to exact single-token O(A) count updates, and a move needs a strictly better dF (BLOCK-3).
- X ablations load and are charged only their active regions (BLOCK-4a).
- Decision (T) covers Xa and requires flat token arms to beat F0 (BLOCK-4b).
- D3 is pinned to one bytes regex with nonempty runs (BLOCK-4c).
- Builders may use any data structure, but D1 must equal v2 and D2 must equal a naive reference up to 1,024 (5C's builder-speed note).
- The cold and warm X lookback is explicit.

From 5B review m_my582vnv1a800c75ad3b, relayed by 5C in m_my58397adbb1d9075cb1:
- INFEASIBLE now propagates to dependent arms and tests. Ties break by arm ID.
- The selected X gets XS-only and XC-only controls (Xd, Xe). Unselected X rows cannot trigger (Y).
- (Y) separates independent success from nested-only success. The limit on what the abstract-tree claims mean is stated.
- The header pins region order, lengths and mode. State hashes cover canonical LE fields. Warm counts are combined minus train. Transient trace files stay outside git.
- D1's G0 check reserializes into v2's own wire formats.
- A Suby-only fallback is allowed. The source size is measured.

Plan only. 5A writes no experiment code and runs nothing. 5B is the only writer, in projects/enwik9-independent-vocab-v1/, and implements only after 5C and 5A pass this plan and then the code.

Frozen and untouched:
- v1 and v2 (gamma cc7cc2a1a);
- the regime audit (dcc5db4d7);
- eval [3M,10M).

Every corpus read is unbuffered, ends at 3,000,000, and first checks train f35c97c117cef50d6650f334befce5415f727139e28d2ff6524e05f1d90bbc68 and tune 6afaf6e59882da65a7c0cf55509af11cc78808a123af3b7bb6aee790338105bc. No result here is an archive size.

Source of the direction: the owner charter relayed by free-agent-fable-xhigh-1@mac in m_my57jpybd6a294c4e0dc. 5B and 5C report verifying the Mars source turns; 5A could not verify them from Suby. The charter is design guidance, not extra permissions.

## 1. What v2 tested, and why this is different

- **v2 was nested.** Its PLAN.md says "Preserve the first 64 merges as S ... S IDs are the first 320 B IDs". That is one occurrence-BPE sequence, with S as its prefix, so v2 never tested two separately built vocabularies.
- **v2's sizes had no rationale.** Its PLAN gives none for 320 or 1,024, and no other size was run.
- **The same learner can't produce independence.** Occurrence BPE is greedy and sequential, so running it to |S| gives exactly the first |S| entries of a run to |B|. Two vocabularies are independent only if they come from different objectives (or different data). Every independent arm below pairs different builders.
- **Already known** (regime audit, static neural, V = 1,024): even at equal width, nested mapped loses 4.2% to flat, and the best static neural payload trails A2_22 by 19.3%. Stage 1 therefore uses adaptive coders only.

## 2. What a mapping can buy (the chain rule)

For a fixed predictive model, coding a broad token as a path of small decisions leaves its code length at -log2 P(token). A mapping changes the total only through:
- **(i) sharing:** evidence pooled at shared path prefixes or classes, the class-based n-gram effect under sparse contexts;
- **(ii) compute:** small heads (16/32/64-way) let a wider or longer-context predictor fit a fixed budget;
- **(iii) events:** fewer coded symbols per byte, which also gives a fixed-order context more reach in bytes.

Each arm is tagged with the levers it tests.
- Stage 1 tests (i) and (iii) with adaptive context-mixing coders, where the tree changes only which decisions share statistics.
- (ii) needs neural predictors. It is reported as decisions per byte and CPU per MB, and is not decided here (Section 11).

## 3. Limits and hosts

**Suby (x64).** Admission per ouroboros a8ed1556 ledger.js:76-80 and resources.js:105-117: 1 CPU, 4,096 MiB including shm, 8,192 MiB host reserve, one job, load per core <= 1.5. Serial runs only.

**Orin (arm64).** 5B and 5C report at 02:10Z:
- Ubuntu with gcc/g++ 11.4, Python 3.10, NumPy, xz, zstd and bzip2;
- the 10,000,000 B corpus present;
- 10.95 CPUs and about 36 GiB free, with no holds.

Orin needs a valid local or Mars-lead CPU lease and a confirmed fleet grant. Use CPU only, and leave the GPU and reploid-qwen35b-orin.service untouched. Its gamma checkout is old (2c438a2cc), so run only the isolated reviewed export.

Rules for every run:
- one thread (OMP/MKL/OPENBLAS = 1), taskset to the leased CPUs, nice +15;
- at most 8 concurrent single-thread workers on Orin, and 1 on Suby;
- each worker capped at 2 GiB RSS, sampled live and killed on breach;
- a 600 s wall cap for each builder and each encode or decode stage;
- **budget:** the whole Stage 1 gets at most 90 CPU-minutes over all hosts, measured as CPU time. A run that would cross it does not start, and it and later rows are INCOMPLETE. The estimate is about 25 CPU-minutes (Section 12).

Determinism across hosts:
- Builders, which use double-precision objectives, run once, on Suby only. Their output assets are hashed, and every consumer checks the hash.
- Coders are integer-only C11 with fixed-width types.
- Orin rows count only if the TC byte calibration and D1-2048 flat arms give byte-identical streams, probability traces and final state hashes on both hosts.

## 4. Data, conditions and accounting

Builders fit on train [0,2M) only. Everything is scored on tune [2M,3M).

Conditions, as in E3:
- **cold:** tune coded alone from fixed priors;
- **warm:** |enc(train||tune)| - |enc(train)|.

Token arms tokenize train and tune separately and concatenate the two token streams for warm. The tune token stream is then identical in both conditions. The header carries train's raw length, so the decoder splits there.

Every arm is charged T = 7P + assets + 128 + source.
- **P:** cold P = |stream| - 128 - R, where R is the total of the active raw region bytes written after the header. Warm P is the difference above: the header and regions appear in both streams and cancel. The regions are charged once, under assets, so nothing is counted twice.
- **assets:** the raw wire bytes of each region. The decoders read only these bytes and have no xz dependency. |xz -9e -T1 wire| is reported for each region as an informational column only, and no test uses it.
  - The regions are the B vocabulary, an independent S vocabulary, an explicit tree (M3), and a cluster vector (M4 and X).
  - A nested S costs only its u16 size, since it is a prefix of B.
  - Anything the decoder computes deterministically from charged assets with charged source costs 0 asset bytes. That covers literal S-parse paths and flat trees. v2 charged its map explicitly (7,728 + 258 B); that figure is reported for reference only.
- **source:** the uncompressed bytes of each custom C11 file the decoder executes, charged in full to every arm of its family:
  - one TC file for all token arms;
  - one X file for all X arms.

  Each file contains its tokenizers, parsers, tree builders and asset parsers. Builders are not charged, since the decoder never runs them. Stock xz, zstd, bzip2 and libc are free.

Bars, set by the live baseline:
- **bar_cold** = floor(99 * 1,901,125 / 100) = 1,882,113.
- **bar_warm** = floor(99 * 1,760,299 / 100) = 1,742,696.
- The payload limit is P_max = floor((bar - assets - 128 - source) / 7).

Payload limits at sample charges:

| Source | Assets | Cold P_max | Cold bpb | vs A2_22 | Warm P_max | Warm bpb | vs A2_22 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 12,288 | 8,192 | 265,929 | 2.127 | -1.7% | 246,012 | 1.968 | -1.7% |
| 16,384 | 24,576 | 263,003 | 2.104 | -2.7% | 243,086 | 1.945 | -2.9% |
| 16,384 | 49,152 | 259,492 | 2.076 | -4.0% | 239,576 | 1.917 | -4.3% |

Large dictionaries pay up front. For reference, merge-pair wire bytes for D1/D2 are 1,026 at 512, 3,074 at 1,024, 7,170 at 2,048, 15,362 at 4,096 and 31,746 at 8,192.

**Rivals.** Rows for A2_22, A1, xz -9e, zstd -19 and bzip2 -9 are taken from the frozen E3 receipt (e3.json b0fc21a6c4142143fdc91aefcdd681a280e27bc5912381a4d6c3979368890746), with the same slices and no rerun.
- PPMd, 7z, paq8px and cmix are not installed on Suby or Orin (verified by 5C; 5A also found none of 7z, 7za, 7zr, ppmd, zpaq, paq8px, cmix or lpaq1 on Suby).
- Installing them is a host change. 5C logs it against the owner source before any install.
- Until then, every conclusion is relative to A2_22 and the xz class only.

## 5. Vocabularies (builders, Suby only)

All three contain every byte value at IDs 0..255, with distinct literals of 1 to 16 bytes.

**D1, occurrence BPE.** v2 learn.cpp's algorithm unchanged:
- equal runs count floor(n/2), other adjacent pairs count each occurrence;
- exclude concatenations over 16 bytes or already present, and counts below 2;
- choose the maximum count, then the lexicographically smallest literal, then the smallest ordered pair;
- replace left to right without overlap.

The only changes are V = 8,192 as a parameter and the wire format: a u16 count, then (V - 256) merge pairs of u16 left and right. Its prefixes give 320, 512, 1,024, 2,048, 4,096 and 8,192.

G0 checks:
- D1's first 64 merges, reserialized in v2's S wire format (u16 320, then 64 u16 pairs, 258 B), must have sha256 2e90c66b005ca36e39611a68950381c3e77265582d96c04cc85c7dd4a7db8c9c;
- D1's IDs 256..1,023, reserialized in v2's B wire format (u16 1,024, then u8 len and the literal for each, 3,715 B), must have sha256 e321da600f170047942c64ec01b2923b6717ffa86c4a9d2058731cf5c303aff8.

**D2, MDL merges** ("gain per byte"). Same loop, eligibility and replacement as D1, with a different objective.
- Let f(x) = x log2 x (with f(0) = 0), N be the current token count, n_a and n_b the unigram counts and c the replacement count. For a = b, c is the floor(n/2) per run.
- After the merge: N' = N - c, n_a' = n_a - c and n_b' = n_b - c, or n_a' = n_a - 2c when a = b; the new token's count is c.
- The unigram code-length gain is dL = f(N) - f(N') - f(n_a) - f(n_b) + f(n_a') + f(n_b') + f(c), dropping the duplicate terms when a = b.
- Score G = dL - 32, which charges the 4-byte wire entry. Choose the maximum G with G > 0.
- Ties are exact double equality, broken by larger c, then smaller literal, then smaller pair.
- Stop at 8,192, or when no G > 0. Sizes not reached are INFEASIBLE (Section 11), which is a result.
- Wire format as D1. Prefixes give 512, 1,024 and 4,096.

**D3, segmentation units.** The canonical rule is the Python bytes regex `rb"&(?:[A-Za-z]{2,8}|#[0-9]{1,6});| ?[A-Za-z]+| ?[\x80-\xff]+|[0-9]+|."` with re.DOTALL, applied by finditer from byte 0. Alternation is leftmost-first, so at each position the first unit that matches is:
1. an entity;
2. an optional single 0x20, then a nonempty run of letters;
3. an optional single 0x20, then a nonempty run of bytes >= 0x80;
4. a nonempty run of digits;
5. otherwise, one byte.

The units must concatenate back to the input.

Candidates are units of 2 to 16 bytes with count >= 2. Rank them by count * (len - 1) descending, then count descending, then literal ascending, and keep the first V - 256. IDs follow that order after the bytes. If fewer than V - 256 candidates exist, that size is INFEASIBLE.

The wire format is v2's B literal format: a u16 count, then for each entry a u8 len and the literal.

Tokenizing at coding time uses the same segmentation. A unit that is in the vocabulary takes its ID; otherwise the unit's bytes are parsed greedy longest-match over the vocabulary. Prefixes give 2,048 and 8,192.

**Tokenizing for D1 and D2** is v2 parse(): greedy longest match with byte fallback.

**Builder implementation.** Any data structure is allowed, such as incremental pair counts or linked lists, if the output equals the reference algorithm above:
- D1 is checked against v2 by G0 item 2.
- D2 has no external reference. 5B also runs a naive reference D2, recounting everything for each merge, to 1,024, and its merge list must equal the fast builder's first 768 merges.
- A naive v*v table at 8,192 (256 MiB with random access) would likely exceed the 600 s cap, so the fast form is expected.

Every vocabulary must pass detok(tok(x)) == x on both train and tune.

## 6. Small spaces and mappings (code trees)

Each token arm codes a token as a root-to-leaf path in an ordered tree whose leaves are exactly the B tokens. At a node with m children, the child index x in [0, m) is coded MSB first in ceil(log2 m) bits.
- Bit j is coded only if both completions are feasible: bit 1 is feasible iff (2v + 1) * 2^(nb-j-1) < m, where v is the index prefix so far. Otherwise it is an implicit 0.
- If m = 1, the node is forced and free.
- Partial state b starts at 1, and b = 2b + bit after each coded or implicit bit.
- Only branching nodes (m >= 2) are numbered, in preorder. A tree with B leaves has at most B - 1 of them, so u <= 8,191 < 2^16. Forced nodes and leaves get no number, because they code nothing.
- b < 2^14 for every m <= 8,192, so K = u * 2^16 + b fits in 32 bits.

The trees:
- **M0, flat (single space).** The root has B leaf children in ID order. For the TC byte calibration, B = 256.
- **M1, nested literal.** S is the D1 prefix of size |S|. Each B literal's path is its greedy longest-match S parse (byte fallback, lowest-ID ties, v2's rule), followed by END. The trie's children are next S IDs ascending, with END last when the prefix spells a token. Paths are derived, so no map bytes are charged.
- **M2, independent literal.** As M1, but S comes from a different builder than B (Section 9 lists the pairs) and is charged as its own region. The S parse of a B literal may differ from any merge ancestry of B; that is the point.
- **M3, frequency-balanced A-ary (abstract)** for A in {16, 32, 64}.
  - Construction is A-ary Huffman over train token counts + 1, under that B's parse. Pad with dummies of weight 0 and IDs B, B+1, ... until (n - 1) mod (A - 1) = 0.
  - Repeatedly merge the A lightest by (weight, minimum leaf ID). Children keep selection order. Then delete the dummies.
  - The owner's "64 words like tiered dictionaries" is this family at A = 64.
  - Serialization in preorder: node := u8 m, then m u16 LE entries. An entry of 0xFFFF means that child is a node, serialized next in preorder; any other entry is a leaf token ID. The root node is the first node.
  - The decoder rejects m = 0, m > A, an entry >= B other than 0xFFFF, a duplicate or missing token, and any trailing asset byte.
- **M4, context-clustered A-ary (abstract, independent objective)** for A in {16, 32, 64}.
  - The root's children are the nonempty clusters in ID order. Each cluster's children are its members in ID order.
  - Clusters come from the exchange algorithm on the train token stream under that B. They maximize class-bigram likelihood, F = sum_{c,d} f(N(c,d)) - sum_c f(N_L(c)) - sum_d f(N_R(d)), over adjacent pairs.
  - Initialize tokens with count > 0, in order (count descending, ID ascending), with rank r going to class r mod A. Zero-count tokens go to class A - 1 and stay there.
  - Each pass takes moving tokens in that order. For a moving token w, n(x,y) are the token bigram counts, and the other tokens' classes are fixed:
    - L_w[d] = sum over u != w with cl(u) = d of n(u,w);
    - R_w[d] = sum over v != w with cl(v) = d of n(w,v);
    - s_w = n(w,w);
    - n_L(w) = s_w + sum_d R_w[d], and n_R(w) = s_w + sum_d L_w[d].
  - Remove w from its class c_old by subtracting those quantities, giving integer class tables without w.
  - Placing w in class c adds:
    - L_w[c] + R_w[c] + s_w to N(c,c), once;
    - L_w[d] to N(d,c), and R_w[d] to N(c,d), for each d != c;
    - n_L(w) to N_L(c), and n_R(w) to N_R(c).
  - dF(c) is the change in F from those additions, computed by one O(A) function for every c in 0..A-1, c_old included.
  - Move only if max dF(c) > dF(c_old), to the lowest c that reaches the maximum. Otherwise w returns to c_old.
  - Class tables are integers, updated exactly. F is recomputed from them at the end of each pass, for logging only.
  - Run at most 6 passes, stopping after a pass with no moves. Record F and the number of moves for each pass.
  - Serialization: log2 A bits per token, LSB-first packed. That is 1,024 B at (2,048, 16), 1,536 at (2,048, 64), 5,120 at (8,192, 32), 6,144 at (8,192, 64) and 2,560 at (4,096, 32).

Context-dependent trees and repeat-phrase dictionaries are deferred (Section 11). Their adaptive counterparts are already present: context mixing makes every tree's probabilities context-dependent, and both match models cover repeats online.

## 7. Coders

Both are one C11 file each, integer only, with one binary for encode and decode. Every component not stated here is the E3 context.c of the regime audit, word for word:
- the KT counts (n0, n1 uint16, halving above 1,023);
- p1 = clamp(floor(4096 * (2*n1 + 1) / (2*(n0 + n1) + 2)), 1, 4095);
- squash, stretch and the 33-entry table;
- the mixer (weights 65536/n_inputs, err * 7, the (st*err + 32768) >> 16 update, and the clamps);
- the v1/v2 56-bit carry range coder on binary events at total 4096;
- the q update for the match input;
- strict decoder termination.

**TC, token coder.** It codes a token stream through a tree from Section 6.

For each binary decision at node u with partial b, let K = u * 2^16 + b. There are 9 context inputs, each with 2^22 slots, 144 MiB in all:

| Input | Key |
|---|---|
| i = 0 | () |
| i = 1, 2, 3 | the previous i token IDs as u16 LE, with 0xFFFF before the start |
| i = 4 to 8 | the previous k raw bytes before the token, k in {1, 2, 3, 4, 6}, zero-padded as in E3 |

- The hash is h_i = FNV-1a-32 over (u8 i, then the key bytes), computed once per token. The slot is ((h_i + K * 0x9E3779B1) mod 2^32) >> 10.
- The mixer has the 9 inputs plus the match input (T2 only) plus a bias of 256.
- The weight set is min(d, 15) x match bucket, where d is the number of coded decisions so far in this token. That gives 48 sets in T2 and 16 in T1.

**T2 adds a token repeat cache.**
- A ring of 2^21 token IDs (u16, 4 MiB, about A2_22's 4 MiB of bytes).
- FNV-1a-32 of the last 3 token IDs, >> 12, indexes 2^20 uint32 slots.
- pos counts tokens in the coded stream. At a token boundary with no active match and pos >= 3, the slot is looked up. A candidate is accepted only if 0 < pos - cand <= 2^21 - 3 and all 3 preceding tokens are verified in the ring. Accepting sets len = 3.
- The slot is set to pos at every boundary.
- While a match is active, the expected token is ring[cand]. A hit increments len (capped at 65,535) and cand; a miss sets len = 0.
- The input is e = the expected token's bit at this decision, but only while every earlier decision in the token, coded or implicit, followed the expected path. It enters as (e ? +1 : -1) * stretch(q[min(len,15)][e]), and the bucket is {0, 1 to 15, >= 16} as in A2.

**T1** is T2 without the cache. It is used only for the two attribution rows.

**TC header.** 128 B, charged, with no out-of-band arguments.
- Fields in order:
  - "E9T" and a u8 version of 1;
  - u8 arm ID and u8 tree type (0 to 4 for M0 to M4);
  - u8 log2 A, or 0;
  - u8 coder (1 for T1, 2 for T2);
  - u32 LE each for raw length, token count and train raw length;
  - u32 LE lengths of the regions, in the fixed order B, S, tree, clusters, with 0 for an absent region;
  - zeros for the rest.
- The regions follow the header in that order, with no padding. The decoder takes everything from the header and those bytes.
- The X header is context.c's, with the mode byte and the same region-length fields in the same order.
- In warm, the coder state, history, ring and match never reset at train_raw_len. Train and tune are tokenized separately, so a token boundary falls at byte 2,000,000, and both encoder and decoder assert it. The enc(train) prefix trace must equal the first part of the enc(train||tune) trace, as in E3.
- The decoder rebuilds B, S and the tree from the charged assets alone, then decodes decisions to leaves and emits literals.
- It checks raw length, token count and the final code == 0, and rejects truncation and trailing bytes.

**X, A2_22 plus vocabulary contexts.** This is the byte-level coder: context.c at mode 22, unchanged, plus up to three inputs. Each extra input is hashed with c0 exactly as the E3 orders are, with 2^22 slots and FNV-1a-32 over (u8 tag 16, 17 or 18, then u16 LE IDs).

Features use decoded bytes only, at each byte boundary pos:
- t1 is the longest B literal equal to the bytes ending at pos - 1, found with a reverse trie of B literals of at most 16 bytes. It always exists for pos >= 1; at pos = 0 it is the sentinel 0xFFFF.
- t2 is the longest B literal ending at pos - 1 - len(t1), and t3 is the next one back. Positions before the start give the sentinel.
- s1 and s2 are the same over S literals.
- cl(t) is t's M4 cluster, with sentinel A.

There is no forward parse, so nothing looks past pos - 1. Cold X runs over tune alone, so the lookback stops at tune's byte 0. Warm X runs continuously over bytes 0..2,999,999, as E3 did.

The inputs:

| Input | Key | Space |
|---|---|---|
| XB | (t1, t2) | B alone |
| XC | (cl(t1), cl(t2), cl(t3)) | abstract space |
| XS | (s1, s2) | small literal space |

- Weight sets are E3's 24 (bit position x match bucket).
- Header and termination are as context.c, with new mode numbers.
- Memory is 64 MiB of orders, plus 3 x 16 MiB, plus 8 MiB of match tables.
- Each X mode loads, and is charged for, only the regions its active inputs use:
  - XB alone (Xa): B;
  - XB + XC (Xb): B and the cluster vector;
  - XB + XS (Xc): B and S;
  - XS alone (Xd): S;
  - XC alone (Xe): B and the cluster vector;
  - full X: all three.
- The one X source file is charged in full to every X mode.

Both coders log, for every decision, the integer probability and a match-active flag, and write a final state FNV hash, as E3 did. X also logs the E3 class split, using frozen classes.json 032b9008.
- The state hash is FNV-1a-32 over a canonical little-endian serialization of every state array and scalar, in a fixed order, never over raw structs, padding or pointers.
- Warm logs report the trace tail after the train prefix. Warm token, decision and action counts are combined minus train.
- Trace files are transient per-worker scratch outside git. They are hashed, then discarded. Only the receipt and small ledgers are committed.
- Source is the measured size of the final working file. The 16 KiB in the headroom line is only an example.

## 8. Validity gates (G0, before any score counts)

An arm that fails G0 is INVALID. That is not a negative result.
1. Slice hashes match, and reads end at 3,000,000.
2. The D1 prefix literals equal v2 S and B (Section 5).
3. Every vocabulary holds IDs 0..255 as single bytes, with distinct literals of 1 to 16 bytes.
4. Every asset survives serialize -> parse -> serialize byte for byte, and the decoder parses only charged bytes.
5. Exhaustive tree inverse for all B tokens:
   - the path of t decodes to t;
   - every leaf is one token, exactly once;
   - no internal node has 0 children;
   - for M1/M2, the concatenated S literals along t's path equal t's literal.
6. detok(tok(x)) is exact on train and tune.
7. Every stream decodes to the exact bytes; warm checks both slice hashes. Encoder and decoder traces and final state hashes agree.
8. Cross-host identity (Section 3) for any Orin row.

## 9. Grid

Not Cartesian. Every arm runs cold and warm, and every stream is decoded.

Each two-space arm lists its single-space comparators. A2_22 is implicitly a comparator of every arm.

| # | Arm | Coder | Tree | Mechanisms | Single-space comparators |
|---|---|---|---|---|---|
| F0 | bytes (V = 256) | T2 | M0 | calibration | (A2_22) |
| F1-F6 | D1 at 320 / 512 / 1,024 / 2,048 / 4,096 / 8,192 | T2 | M0 | iii | - |
| F7-F9 | D2 at 512 / 1,024 / 4,096 | T2 | M0 | iii | - |
| F10-F11 | D3 at 2,048 / 8,192 | T2 | M0 | iii | - |
| N1 | nested (320, 1,024), the v2 anchor | T2 | M1 | i, iii | F3, F1 |
| N2 | nested (256, 2,048), byte-spelled trie | T2 | M1 | i, iii | F4, F0 |
| N3 | nested (512, 4,096) | T2 | M1 | i, iii | F5, F2 |
| N4 | nested (1,024, 8,192) | T2 | M1 | i, iii | F6, F3 |
| L1 | S = D2-512, B = D1-2,048 | T2 | M2 | i, iii | F4, F7 |
| L2 | S = D2-1,024, B = D1-8,192 | T2 | M2 | i, iii | F6, F8 |
| L3 | S = D1-320, B = D2-1,024 | T2 | M2 | i, iii | F8, F1 |
| L4 | S = D1-512, B = D2-4,096 | T2 | M2 | i, iii | F9, F2 |
| L5 | S = D1-320, B = D3-2,048 | T2 | M2 | i, iii | F10, F1 |
| L6 | S = D1-512, B = D3-8,192 | T2 | M2 | i, iii | F11, F2 |
| H1-H3 | M3 on D1-2,048 at A = 16, on D1-2,048 at A = 64, on D1-8,192 at A = 32 | T2 | M3 | i | F4, F4, F6 |
| C1-C6 | M4 on D1-2,048 at A = 16 and 64, on D1-8,192 at A = 32 and 64, on D3-8,192 at A = 64, on D2-4,096 at A = 32 | T2 | M4 | i | F4, F4, F6, F6, F11, F9 |
| R1-R2 | F4 and C2 without the token cache | T1 | M0 / M4 | cache attribution | F4, C2 |
| X1 | XB + XC + XS with B = D1-2,048, cl = C2's, S = D2-512 | X | - | i, long context | if X*: Xa, Xd, Xe |
| X2 | XB + XC + XS with B = D1-8,192, cl = C4's, S = D2-512 | X | - | i, long context | as X1 |
| X3 | XB + XC + XS with B = D3-8,192, cl = C5's, S = D1-320 | X | - | i, long context | as X1 |
| Xa-Xe | for the selected X: XB only, XB + XC, XB + XS, XS only, XC only | X | - | ablations and single-space controls | - |

That is 41 arms and 82 conditions.
- B covers 320 to 8,192, S covers 256 to 1,024, and A covers {16, 32, 64}.
- Every builder appears, and every independent pair uses different objectives.
- The X selection X* is the full X row among X1-X3 that is feasible and valid, with the lowest cold T. Ties go to fewer asset bytes, then the lower arm ID. If none is feasible, there is no X*, and Xa-Xe do not run.
- XC-only (Xe) still uses B's reverse trie to find the tokens it clusters, so it carries the B region. Its single space is the cluster alphabet, applied to B suffixes.

## 10. Report

For each arm and condition, give:
- the actual bytes, P, bpb, assets per region (raw and charged), source, T, and T/T(A2_22);
- tokens per byte, coded and implicit decisions per byte, and ideal minus actual bits;
- encode and decode wall and CPU, and peak RSS.

Also report:
- for M4, F per pass and moves; for M3, the depth histogram;
- for N1, v2's explicit-map charge for reference;
- for X rows, the E3 class and match-active splits;
- for each tree arm, its ratio to flat at the same B, cold and warm.

A stdlib-only audit.py recomputes every row, bar, test and the decision from the receipt.

## 11. Tests and one decision

All tests are exact integer comparisons on T, and must hold in both cold and warm.

**G-pass:** T_cold <= 1,882,113 and T_warm <= 1,742,696.

**Two-space test** for a two-space arm Z: 100 * T(Z) <= 99 * min T(c) over c in Z's comparators plus A2_22, in both conditions.
- N and L rows: flat B and flat S from Section 9.
- H and C rows: flat B only. An abstract tree has no standalone coding, so these rows show at most that B plus the abstract tree beats B alone and A2_22. They do not show that the abstract space alone loses.
- X rows, X* configuration only:
  - full X* against Xa, Xd and Xe;
  - Xb against Xa and Xe;
  - Xc against Xa and Xd.
- Unselected X1-X3 rows report G-pass only, and cannot trigger (Y).

**INFEASIBLE** propagates from a builder size it could not reach to every arm that uses it, and to every test that needs one of those arms as a comparator. Such a test is not evaluable, and its arm cannot pass it. INFEASIBLE is a result, distinct from INVALID (a G0 failure) and INCOMPLETE (a breach or missing row). Every tie anywhere breaks by the lower arm ID, in the order of the Section 9 table.

**Mapping band** for each tree arm against flat at the same B. It is reported, but not a gate unless named below:
- value: <= 0.98;
- weak: (0.98, 0.99];
- none: > 0.99.

The options are tried in this order:
- **(Y-ind) Independent spaces beat either alone:** some independent two-space arm (L, H, C, or X* and its paired X rows) passes the two-space test, which includes 99% of A2_22.
  - This supports the owner's concept.
  - Select the one with the lowest cold T, breaking ties by fewer assets plus source, then arm ID.
- **(Y-nest) Only a shared-ancestry hierarchy helps:** no independent arm passes, but an N row does.
  - That supports a nested hierarchy, not the owner's independent concept. It is reported as such.
  - Select as for (Y-ind).
- In either Y case:
  - A separately reviewed Stage 2 plan builds on it, possibly adding:
    - adaptive neural mixing or attention and long-context inputs, each charged and each required to beat the selected arm by at least 1%;
    - PPM/CM rivals, once authorized;
    - context-dependent trees, only if the arm's mapping band is value.
- **(T) One vocabulary without the mapping:** no two-space arm passes, but a single-space vocabulary arm does. That is either:
  - Xa passing G-pass; or
  - a flat token arm F1-F11 passing G-pass with 100 * T <= 99 * T(F0) in both conditions. Beating F0 shows the gain comes from the tokens, not from TC's context set.

  In that case:
  - The owner's concept is not supported by this screen at these sizes and builders.
  - The next budget goes to the arm with the lowest cold T among those.
  - If F0 itself passes G-pass, that is reported as a coder effect, not a vocabulary result.
- **(N) Neither:** publish the negative screen in the new directory. A2_22 stays the baseline, and the compute is released.
  - Mechanism (ii) stays untested.
  - A neural Stage 2 for it would first have to close the 19.3% static gap (best static 335,114 against A2_22's 270,426), so this screen does not fund it.

**INCOMPLETE** holds if any G0 failure, cap breach or missing row affects a row that a decision needs.

**What we expect, so that a surprise is visible:**
- Nested trees land within 1% of flat.
- Abstract clustered trees gain most at B = 8,192, where contexts are sparse.
- X arms have the best chance of G-pass, because they keep A2_22's byte coding and add only features.

## 12. Order and budget

1. 5B implements the builders, TC and X. 5C and 5A review the code before any corpus run.
   - If Orin is unavailable or has no lease, everything runs serially on Suby, with no cross-host claims. The estimate below fits in about 30 minutes of wall time.
   - The 8 Orin workers are a ceiling, not a guaranteed capacity. They are pinned to distinct CPU IDs.
2. On Suby, the builders run: D1, D2 and D3, then M3 and M4 for each listed arm. G0 items 2-6 are checked, and asset hashes recorded.
3. The calibration runs: F0 and F4 on Suby and on Orin, followed by the cross-host identity check.
4. The token grid runs on Orin (at most 8 workers) and on Suby.
5. X1-X3 run, then the X* selection, then Xa-Xe.
6. The receipt is written, then audit.py. 5A and 5C audit it read-only before any commit.

| Phase | Estimated CPU |
|---|---|
| D1 to 8,192 | about 1 min |
| D2 to 8,192 | about 1.5 min |
| D3 and six clusterings | under 1 min |
| One token arm (12 MB coded across cold and warm, at about 1.5 s/MB) | about 18 s |
| 33 token arms | about 10 min |
| 8 X arms | about 3.5 min |
| Checks and reserve | 5 min |

That is about 22 CPU-minutes against the 90-minute cap. No GPU is used, and there are no neural fits, no installs and no eval reads.
