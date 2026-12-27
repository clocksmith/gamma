North star: lowest complete lossless cost of enwik9-style text. This audit asks where the next experiment's budget goes: a better predictor, a memory for repeated text, or neither.
Headroom: xz codes tune [2M,3M) in 303,888 B (2.431 bpb). The lowest v2 neural payload is C7 at 365,652 B (2.925 bpb). C6 has the lowest neural total, 2,655,042 B, from a 373,276 B payload (2.986 bpb). The mapped arm is 389,314 B (3.115 bpb). The v2 bars are 2,106,070 B ordinary and 1,966,964 B history, for 7P + assets + 128 + source.

# T5 regime audit: three competing explanations (5A draft r3, for 5C review)

r3 changes from r2 (ec89e353...), from 5C reviews m_my56i8qrf8f2893ea2b9 and m_my56iv4l53802e30bc9c and 5B note m_my56ihdh3791ae7bb04e:
- The coder is now the v1/v2 56-bit carry range coder, used for binary events.
- E3 hashing, counts, mixer, match model and squash/stretch are specified exactly.
- A2 verifies every match candidate in a ring buffer.
- E1/E2 workers get a 900 s wall cap.
- R4 says identical, R2 strips 0x20 only, and classify.py is pinned.
- A2 adds a match-active split.
- The b2 test is the integer 100*T(A2) <= 99*T(A1).
- The warm-against-A0 wording is qualified, and the repeat-concentration wording corrected.
- C6 direct has 4 scale bytes, so 89,180 B.

r2 changes from r1 (7e325df7...):
- Corrected the headroom line.
- E3 adaptation is now judged as A1 warm against A0, since both have seen train.
- Added a cold bar over all measured rivals.
- One A2 window is selected for both bars.
- Decision (b) is split into b1 (adaptation) and b2 (adaptation plus memory).
- Adopted 5B's A0 snapshot, fixed priors, warm decode and source rules.
- Fixed the E1/E2 proximity rule to the ordinary P_max.

Plan only. 5A writes no experiment code and runs nothing. 5B implements only after 5C passes this plan and then the code. v1 and v2 stay frozen (gamma cc7cc2a1a) and eval [3M,10M) stays sealed. Diagnostics live in a new directory outside both pilots. Corpus reads are unbuffered, end at 3,000,000 and check train f35c97c1... and tune 6afaf6e5... first. Neural rows are float estimates; E3 rows are real streams. No result here is an archive size.

## Limits (Suby admission)

5A verified these in ouroboros a8ed1556, deco/mesh/tools/lead/ledger.js:76-80 and resources.js:105-117. Admission allows 1 CPU, 4096 MiB including shared memory, an 8192 MiB host reserve, one job and a load per core of at most 1.5.

At 01:28Z the load was 2.29 on 4 cores, 20,875 MiB was available and swap was full at 2047/2047 MiB. 5B's live check at 01:27:40Z found no claims or holds.

Rules for every run:
- Take an exclusive suby-cpu lease.
- Pin one CPU with taskset, run one thread (OMP/MKL/OPENBLAS=1) at nice +15.
- Cap each worker at 2 GiB RSS, sampled live and killed on breach. Run serially.
- Wall caps are 600 s for each E3 encode or decode stage and each rival, and 900 s for each E1/E2 neural worker, since one CPU at nice +15 shares the host with a 15-minute backup service.
- The whole audit gets at most 30 CPU-minutes, measured as CPU time. If a run would exceed that, it does not start, and its row and any later rows are INCOMPLETE. An E3 decision already reached stands.
- Any breach, missing row or failed inverse makes the result INCOMPLETE, with no conclusion.

## Data, conditions and accounting

Static components fit on train [0,2M); everything is scored on the exposed tune [2M,3M). Every adaptive arm and every rival runs under two conditions:
- **cold:** tune is coded alone from an empty state.
- **warm:** |enc(train||tune)| - |enc(train)|, the marginal cost of tune continuing one stream. Train is not charged as an asset here, because this models the single-stream full-corpus regime.

The rivals are xz -9e -T1, zstd -19 -T1 and bzip2 -9, all installed, and they run under both conditions. PPMd, paq and cmix are not installed, and installing them needs separate authority. A1 and A2 are the PPM/CM-class family.

Cold starts use fixed priors written as constants in the source: zero counts and fixed initial mixer weights. Nothing is derived from data, so cold assets are 0. Warm runs decode both enc(train) and enc(train||tune), and require the train hash and both slice hashes on the reconstruction.

The bars:
- **Cold:** bar_cold = min(2,106,070, floor(99 * min_r(7*P_cold_r + 128)/100)), over the audit rivals xz, zstd and bzip2. The first term is v2 bar0. If bzip2 or anything else measured here is stronger, it sets the bar.
- **Warm:** bar_warm = floor(99 * min_r(7*P_warm_r + 128)/100), over the same rivals.

Every arm is charged T = 7P + assets + 128 + source. Source is the uncompressed bytes of each custom file the decoder executes, counted once per arm; stock xz, zstd, bzip2 and libc are free. The payload limit is P_max = floor((bar - assets - 128 - source)/7). Memory and decode time are reported and capped, not converted to bytes.

E3 source rules:
- The E3 coder is one C11 file, charged in full to every E3 arm, A1 included.
- stretch and squash come from a compact integer recurrence inside that file, with no external tables.
- Report the byte span of the repeat-cache code separately. Charging it to A1 is conservative against A1, so an A1 selection is robust.
- Per-class code lengths exist only for the entropy-coded arms. Stock compressors give no probability trace, so rivals are reported in aggregate only.

## Byte classes, frozen before any model run

The canonical spec is 5A's classify.py, sha256 3cee8ef6dc3a11c2d1a1bace7c50ce723f628b1234a9c99f1110a202f7539724. It ran once, with no edits after the run. Where the prose below and the code differ, the code wins.
- **markup** is the union of:
  - R1: an XML tag, '<' through the next '>' within 512 B, with no '<' or '\n' inside.
  - R2: a line whose first byte that is not ASCII 0x20 (only 0x20 is stripped) is '<', and whose last byte before '\n' is '>'.
  - R3: entities &[A-Za-z]{2,8}; and &#[0-9]{1,6};.
  - R4: runs of two or more identical bytes, one of [ ] { } ' =, plus every '|'.
  - R5: lines starting with * # : ; | ! or "{|", or lines that are wholly "[[...]]".
  - R6: https?:// up to the first space, ], |, \n or <.
- **prose** is everything else.
- **repeat32** marks a byte covered by a 32-byte window whose exact bytes occurred at an earlier start. Warm looks back into train; cold looks back into tune only.

5A's single pass found:

| Class | Bytes |
|---|---:|
| markup | 391,815 |
| prose | 608,185 |
| warm repeat32 | 86,236 (69,211 markup, 17,025 prose) |
| cold repeat32 | 73,212 (60,564 markup, 12,648 prose) |

The sha256 values are 06682f76... for the class vector, 5ad4d009... for warm repeat and a007dc0f... for cold repeat. 5B's implementation must reproduce all three before any model runs.

What these numbers already show:
- Exact repeats of 32 bytes or more cover only 8.6% (warm) or 7.3% (cold) of tune, and 80% of them are markup.
- A long-repeat cache can save at most what those bytes cost. Any larger gain has to come from the adapting context model itself.

## E3 (priority): adaptation and repeat memory matter more than architecture

**Claim.** v2's predictors lost mainly because they are frozen and see at most 8 tokens, while xz adapts and copies.

**Model.** One C11 file, integer only, with one binary for both encode and decode.
- Bytes are coded as 8 binary decisions, most significant bit first, with partial-byte context c0 in 1..255.
- Orders k are {0,1,2,3,4,6}.
  - Order 0 indexes c0, 256 slots.
  - Order 1 indexes (previous byte, c0), 65,536 slots.
  - Orders 2, 3, 4 and 6 hash the previous k bytes and c0 jointly into 2^22 slots each, 4 x 16 MiB = 64 MiB. Per byte, h_k = FNV-1a-32 over (k, previous k bytes), starting from offset basis 2166136261 with prime 16777619. The slot is ((h_k + c0*0x9E3779B1) mod 2^32) >> 10.
  - Before tune's 6th byte, a cold history is zero-padded on the left.
- Each slot holds counts n0 and n1 as uint16, starting at 0. After coding bit y, n_y += 1. If n0+n1 > 1023, then n0 >>= 1 and n1 >>= 1.
- The bit probability is p1 = clamp(floor(4096*(2*n1+1)/(2*(n0+n1)+2)), 1, 4095).
- squash(d), for integer d, is 0 if d < -2047 and 4095 if d > 2047. Otherwise, with t = {1,2,3,6,10,16,27,45,73,120,194,310,488,747,1101,1546,2047,2549,2994,3348,3607,3785,3901,3975,4022,4050,4068,4079,4085,4089,4092,4093,4094}, i = (d+2048)>>7 and w = d&127, it is (t[i]*(128-w) + t[i+1]*w + 64) >> 7.
- stretch(p) for p in 0..4095 is the inverse table, built at startup: for x from -2047 to 2047, v = squash(x), and stretch[j] = x for every j from the previous v + 1 through v; the remainder up to 4095 is 2047. These 33 constants are the only table, and they live in the file.
- Mixer:
  - inputs are st_i = stretch(p_i) for each order (and the match input in A2), plus a bias input of 256;
  - weights are int32, initialised to 65536/n_inputs (fixed priors);
  - dot = clamp((sum of w_i*st_i in int64) >> 16, -2047, 2047), and p = clamp(squash(dot), 1, 4095);
  - after bit y, err = ((y<<12) - p)*7 and w_i = clamp(w_i + ((st_i*err + 32768) >> 16), -2^22, 2^22), in int64. That is the lpaq rate, about 0.0017 in log-loss units;
  - A1 selects a weight set by bit position (8 sets). A2 selects by bit position x match bucket {0, 1-15, >=16} (24 sets).
  - A0 neither updates nor clamps.
- The coder is the v1/v2 56-bit carry range coder (gamma da211e446 classical.py: TOP=2^48, M=2^56-1, carry/cache/ff_count, 8 ShiftLow at the end), applied to binary events.
  - It uses total 4096 with cdf {0, 4096-p1} for bits {0, 1}: bit 0 has frequency 4096-p1 and bit 1 has p1, both at least 1.
  - unit = width >> 12. Because width >= 2^48 after renormalization, the interval cannot collapse.
  - The header carries the raw length. The decoder requires the leading zero, the exact count, exact consumption and code == 0, and rejects truncation and trailing bytes.

**Arms.**
- **A0, frozen:** the state after coding train (counts and mixer) is written as a canonical little-endian snapshot. The decoder loads it and resets the byte-history context at the start of tune, then codes tune without updates. The snapshot is charged as assets and its bytes are reported. A0 is a diagnostic, not a candidate, and has no warm variant.
- **A1, adaptive:** the same model, with every count and weight updated after each bit, identically in encoder and decoder. Run cold and warm.
- **A2, A1 plus a bounded repeat cache:**
  - The history is a W-byte ring buffer, with W one of {2^16, 2^22}.
  - The FNV-1a-32 hash of the last 6 bytes, >> 12, indexes 2^20 uint32 slots. Each slot holds the position just after the most recent occurrence.
  - At each byte boundary with no active match, the slot is looked up. A candidate cand is accepted only if 0 < pos - cand <= W - 6 and all 6 preceding bytes are verified equal in the ring buffer, so hash collisions never predict. Accepting it sets len = 6.
  - At every byte boundary, after any lookup, the slot is set to pos.
  - While a match is active, the expected byte is ring[cand], and len is capped at 65535. After each byte, a hit increments len and cand; a miss sets len = 0 and the match ends.
  - The expected bit e is the corresponding bit of the expected byte, but only while the partial byte so far agrees with it; otherwise the input is 0.
  - q[l][e], for l = min(len,15), is a uint16 12-bit probability that e is right, starting at 2048 (a fixed prior). The mixer input is (e ? +1 : -1)*stretch(q). After the bit, q += ((hit<<12) - q) >> 5.
  - With no match, the input is 0 and the bucket is 0.
  - A2 additionally logs ideal bits split by match-active (len >= 1, or an accepted candidate) against inactive, by markup or prose. That is alongside the frozen repeat32 split, so gains on repeats of 7-31 bytes are visible.
  - Run cold and warm.

**Grid.** 7 streams: A0, A1 cold and warm, and A2 at both windows, cold and warm. Plus 6 rival streams. Every stream is decoded and sha-checked, with both slice hashes for warm.

**Report.** For each arm, give:
- the actual bytes and bpb;
- the ideal code length per class (markup or prose by repeat32 or novel), summed from the integer probabilities, with the ideal-minus-actual gap;
- encode and decode wall and CPU seconds, peak RSS, source bytes and assets.

The expected cost is under 2 CPU-minutes.

**Selection.** Exactly one A2 window is selected, the W with the lowest cold T, with ties going to the smaller W. That single selection is the one tested against both bars. No window is picked per bar.

A1 and the selected A2 each pass if:
- T_cold <= bar_cold, which means P_cold <= floor((bar_cold - 128 - source)/7). With v2 bar0 that is 298,508 B (2.388 bpb) at 16 KiB of source, or 296,167 B at 32 KiB; a stronger measured rival lowers it;
- T_warm <= bar_warm, where T_warm(arm) = 7*P_warm + assets + 128 + source. Source and assets are charged on the warm side too.

**What would change our minds.**
- **Adaptation:** A1 warm against A0. Both have seen train. Besides updating during tune, they differ only in A1 carrying the last 6 train bytes of context where A0 resets, and in flush bytes. Both effects are bounded and are reported. Also report A1 cold against A0, which tests learning from scratch against frozen train knowledge.
- **Supports E3:** A1 warm has at least 5% fewer tune bits than A0, and A1 or the selected A2 passes both bars.
- **Refutes E3:** A1 warm improves on A0 by less than 2%, and A2 improves on A1 by less than 1% under both conditions. Then adaptation is not the lever, and E1/E2 become the open route.
- **Memory specifically:** A2's gain over A1 is measured in tune bits per condition. If at least 80% of that gain falls on repeat32 bytes, the cache gain is concentrated on long exact repeats. 80% of those are markup at warm, but that alone does not make the cache a markup copier. Report the markup and prose shares and the match-active split.
- **Neither:** neither A1 nor the selected A2 passes both bars, and both miss the best rival by more than 1% under both conditions.

## E1: output bottleneck

**Claim.** Linear(H,16) followed by Linear(16,V) caps the logits at rank 16 plus bias. It constrains logits but does not by itself establish the loss.

**Runs.** Copy v2 predictors.py into the diagnostic directory and parameterize only r and H. Everything else matches the frozen v2 setup:
- seed 20261225, AdamW with a cosine schedule;
- 4 passes of 3,907 batches each, and an 8-token context;
- one thread, so the reference arms are rerun and v2's 2-thread receipt values are not mixed in.

The four runs are flat C7 at H=470 with r=16 (reference) and r=64, and byte C6 at H=214 with r=16 (reference) and a direct Linear(H,256).

| Arm | Neural (B) | Assets (B) | Forward per pass | P_max ordinary | P_max history |
|---|---:|---:|---|---:|---:|
| C7 H470 r16 | 107,518 | 111,233 | 69.96 G (1.00x) | 284,958 | 265,086 |
| C7 H470 r64 | 179,422 | 183,137 | 129.64 G (1.85x) | 274,686 | 254,814 |
| C6 H214 r16 | 41,982 | 41,982 | 69.82 G (1.00x) | 294,851 | 274,979 |
| C6 H214 direct | 89,180 | 89,180 | 164.35 G (2.35x) | 288,108 | 268,236 |

C7 at r64 breaks the v2 asset caps, so it is a diagnostic only. C6 direct has no projection layer, so it has 4 scale bytes (emb, W1, head, ReLU).

**Report.** For each run, give the parameter count, the serialized bytes from the v2 formula, the MACs, wall and CPU time, RSS, tune bits, and P = ceil(bits/8).

**What would change our minds.**
- **Binding:** r64 or direct cuts tune bits by at least 5% at the same H. Then all v2 neural comparisons understated capacity, and no future arm keeps r=16.
- **Not binding:** the cut is under 2%, which rejects E1.
- **Either way:** reaching P_max needs -24.9% for C7 r64 and -22.8% for C6 direct. E1 alone cannot advance a design.

## E2: mapped vs flat at equal hidden width

**Claim.** Mapped lost because its 2.15 times as many decisions cut H from 470 to 163, not because the factorization is worse.

**Runs.** A 2x2 of {flat, mapped} by H in {163, 470}, all with r=16.
- The v2 prefix slots stay at exactly 16, including the 8 that are always zero. Trimming them is a separate claim.
- Forced steps are free, and every ambiguous END is coded and kept, not deducted.
- Flat at H470 is reused from E1. The new runs are flat H163, mapped H163 (a rerun) and mapped H470.

**Extra compute, labelled.**
- Mapped H470 uses 184.42 G forward MACs per pass, 2.63 times the cap. It breaks both v2 caps (neural 124,818 > 110,592; assets 136,519 > 131,072), so it is a diagnostic only. Its P_max is 281,346 ordinary and 261,473 history.
- Flat H163 uses 0.47 times the cap; its P_max is 291,449 and 271,577.

**What would change our minds.**
- **Value:** mapped at H470 has tune bits no more than 0.98 times flat at H470. Then v2's loss was its compute rule. The next static candidate would cache W1's history half once per token, which is exact and gives H=243 at 70 G, or H=315 with the dead slots dropped. It would still have to beat the E3 baseline.
- **No value:** mapped at H470 is above 0.98 times flat. Then this S/B hierarchy has no width-independent value at V=1024 and is retired.
- **Always report** the width elasticity of both arms and how much of v2's per-copy gap of 23,662 B (189,299 bits) is recovered at equal width.

## Order and budget

1. 5B reproduces the class hashes, with no model.
2. E3 and the rivals run, followed by the E3 report and decision.
3. E1 runs.
4. E2 runs.

E1 and E2 never start before the E3 report. CPU estimates are scaled from the v2 receipt by MACs:

| Run | Estimated CPU |
|---|---:|
| C6 r16 | 84 s |
| C6 direct | 196 s |
| C7 r16 | 102 s |
| C7 r64 | 189 s |
| flat H163 | 48 s |
| mapped H163 | 142 s |
| mapped H470 | 374 s |

That is about 19 CPU-minutes, plus under 2 for E3. Every estimate is under the 900 s neural cap, and the 374 s estimate has 2.4x of margin. v2 mapped peaked at an upper estimate of 821 MB.

If E3 already beats every static neural payload by more than 25%, E1 and E2 run as explanation only. They cannot change the decision unless an arm comes within 5% of its P_max.

**Proximity rule.** Every E1 and E2 arm uses the same test: estimated P <= 1.05 * its ordinary P_max, with its own assets, from the tables above. The ordinary bar is the looser of the two, so failing it fails both. Any advance still needs a separately reviewed plan that meets both bars. The 5% and 2% binding thresholds in E1 and the 0.98 threshold in E2 are relative changes in tune bits at the same H, separate from P_max.

## One decision

The options are tried in this order:
- **(b2) Adaptation plus repeat memory:** E3 is supported and the selected A2 passes both bars. In addition, either A1 fails a bar (so the cache is what gets the design past it), or 100*T(A2) <= 99*T(A1) in exact integer arithmetic, with full charges, under both cold and warm.
  - A separately reviewed plan makes A2 the baseline.
  - Online neural updates, and Orin, come only as an increment that must beat that baseline by at least 1% after all charges.
- **(b1) Adaptation without memory:** E3 is supported and A1 passes both bars, but (b2) does not hold. That covers A1's T being at or below A2's, and 100*T(A2) > 99*T(A1) in either condition. The simpler A1 wins ties.
  - The next budget goes to the adaptive predictor, not a repeat memory.
  - Online neural updates, and Orin, follow the same rule against A1.
- **(a) Better static predictor:** only if E3 is refuted and an E1 or E2 arm meets the proximity rule. That needs a static gain of 21% or more and is not expected.
- **(c) Neither:** anything else. Publish the negative result in the audit directory and release the compute.
