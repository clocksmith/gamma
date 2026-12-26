North star: [Gamma goals](../../GOALS.md), improve lossless real-byte compression, not token count or loss alone.
Headroom: the verified xz 7 MB control is 1,942,080 bytes; the 1% ceiling is 1,922,659 bytes, leaving 1,791,587 payload bytes at the 128 KiB asset cap before framing and decoder.

# Dictionary and deterministic tiny neural coder pilot v1

Draft for independent Gate 0 review. Not frozen, no experiments run. This is a new bounded pilot. Read the archived enwik9 corpus file only; do not alter retired experiments, claims, results, or literals. No 1 GB run. Prior endpoint428 claims are withdrawn; FX2 lacked complete package accounting and full 1 GB decode, Rule Z lost to trained zstd on CodeNet, and physical XML/body separation previously hurt. The historical frequency-ordered tokenization result motivates a matched rank-transform control rather than a claim on this split.

The machine-readable proposed contract is [experiment.json](experiment.json). It fixes the decimal 2 MB training, 1 MB tuning and 7 MB evaluation slices and hashes, exact controls, model dimensions and training recipe. The prefix has been exposed in historical research; no blinded-holdout claim. Evaluate only frozen assets and context reset at each slice boundary. Full 10 MB roundtrip is a correctness endpoint, not a second selection target.

## Arms

C1 untrained zstd-19; C2 trained zstd-19 with dictionary charged; C3 xz-9e; C4a/b the same learned vocabulary and 1/2-byte frequency rank code compressed with zstd/xz; C5 static token-unigram integer range coder; C6 byte-level neural control with identical raw byte training, cap and neural/coder family. Candidate uses byte BPE or BITS greedy-byte learned vocabularies of 512 or 1,024 entries. Use a bounded greenfield byte-pair BPE and explicitly labelled BITS-inspired greedy token-gain-per-stored-byte builder; both train only on the 2 MB stream. This is not the frozen BITS engine or historical archive reproduction. Learned fragments use deterministic longest match for all tokenized arms (byte fallback, lowest token ID ties).

Choose one candidate and each tunable control configuration by the same 7-times-tune-payload plus one-copy assets/framing/source objective. Select solely on tune. The preliminary screen is deliberately optimistic and charges zero custom decoder source uniformly for every arm, as well as zero custom framing. Four deterministic shuffled training passes and equal update counts preserve data exposure and optimization opportunity; the integer model can saturate unseen activations instead of aborting. Use actual classical and rank-coded zstd/xz payloads, static CDF reference coder payload, and ideal float cross-entropy bytes for neural arms. An incomplete arm stops qualification; no tuning on eval. If the candidate cannot reach 99% of the best projected control, STOP before implementing the C11 decoder and report a budget-stopped negative result, not an exact compression score.

## Deterministic final codec, only if tuning passes

The same integer forward routine drives encoder and independently built decoder: tied int8 embedding, int8 dense weights, int32 biases, integer ReLU and signed int16 projection, explicitly rounded shifts, int64 checked accumulators and bounded saturation. Select power-of-two fixed scales using train-only maxima; details in the contract. Q8.8 logits feed the counted Q0.24 exp2 LUT, minimum-one Q16 frequencies, deterministic remainder allocation and 56-bit carry-safe range coder. Count exact stream flush and framing; reject malformed counts, invalid vocabulary, arithmetic overflow, corrupt/truncated content and trailing bytes; independently restore exact raw length/hash.

Complete size: stream + vocabulary/rank/CDF tables + quantized weights/biases/scales/LUT + framing/hash + one uncompressed standalone required custom decoder source. Backend executable bytes are zero only for existing generic zstd/xz; count custom inverse code symmetrically. Byte regions disjoint; exact sum, sizes and SHA256. Report source vs compressed-source/stripped decoder sensitivity separately. Final qualification is eval_7m complete candidate size <= floor(99 * min(C1..C6 actual totals) / 100), all matched controls valid, exact cross-architecture decode and frozen full-10M roundtrip. No rescue sweeps or scale-up.

## Gates

Gate 0: independent reviewer verifies exact proposed contract, hashes, training fairness, budgets and scope before freeze. Freeze plan and experiment hash before any training.
Gate 1 if early screen passes: strict C11 GCC Suby ASan/UBSan and Apple clang strict+UBSan; 250k fixture; independent arm64/x86_64 encode/decode parity, planted header/dictionary/weight/stream corruption, trailing input and truncation rejection.
Gate 2 if Gate 1 passes: complete byte and source accounting, exact independent 7M and full10M roundtrip, outcome review. If budget stop triggers instead, independently verify tuning arithmetic and that no eval execution or archive claim occurred.

Run only bounded CPU work; no GPU leases. Per arm maximum two cores, 2 GiB peak RSS, ten minutes training, ten minutes per encode, ten minutes per decode. Record elapsed time, memory, exact input and artifact hashes, tool versions. Stop an arm on cap failure. Code and small receipts only in Git. Keep all historical files intact.
