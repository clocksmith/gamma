# Two bytes throughout, including the BF16 endpoints

The independent [grouped calculation](grouped.json) and the [single-buffer check](checked-mac.json) agree on every one of 100 changes, each at three sites. Six changes remove H from HCV. There are ten returns to the **empty integer** state. One additional decode restores the **original BF16** hashes at layers 11, 17 and 23. Nothing reloads the weights between entry and exit. The first completion of that last decode and tree calculation on one Mac thread took 54.53 ms. It exceeds 20 ms. This correctness run includes extra flat SHA checks outside the call. The [separate clock](CLOCK.doc.jsonl) counts every requested transition in each idle regime.

## What is stored

The three matrices occupy 42,467,328 bytes for 21,233,664 weights. Promoting the BF16 inputs to FP32 would cost exactly as many bytes as holding a BF16 backup. Here the active words are signed 16-bit integers. The ordinary grid round trip would lose 414,167 original BF16 words. The implemented code spends 1,573,311 recovery bits **inside** those matrices. It changes 599,651 grid coordinates by one unit each. There is no external copy of the weights. It still needs 6,912 bytes of row exponents and the same frozen adapter factors for removal. [Why the inverse works](PROOF.doc.jsonl).

The [first attempt](PLAN.doc.jsonl) rejected 12 rows for lack of space. The [second attempt](GROUP.doc.jsonl) lets 32 neighboring rows share positions. The tightest of the 216 blocks has 78,347 unused positions after encoding. The most demanding block uses 11,538 bits. In all combinations the signed integer extrema are −24,909 and 24,884. The alphabet test independently compares 747,822 pairs of source word and exponent with the enumerated preimages. It includes negative zero. Separate fixtures exercise preflight rejection of invalid input, insufficient capacity and overflow.

| Active form | Extra recovery stream, bytes | Error as a percentage of intended motion, range over 15 sets | BF16 exit |
|---|---:|---:|---|
| Plain integer | 0 | 0.5104–0.8443 | Unavailable |
| Integer plus side index | 196,756 plus 868 for offsets | 0.5104–0.8443 | Exact |
| Integer with embedded recovery | 0 | 0.5562–0.9647 | Exact |
| Ordinary FP16 reference | See [its inverse study](../narrow_merge/README.md) | 0.6947–2.0756 | Depends on recovery method |

Error divides the norm of the difference from the direct FP32 target by the norm of the combined FP32 update across the three matrices. Integer displacements round each specialist separately so they can be removed in any order. Embedding costs error relative to plain integers and gives lower error than the ordinary FP16 reference on all 15 combinations. This does not measure predictions. The four [fixed packets](../float_merge/PLAN.doc.jsonl) are numerical inputs. They have no claim to four working skills.

The live array is the same size for all three integer arms. The four FP32 factor payloads total 1,032,192 bytes. Their files add 192 bytes of metadata and checksums. One registration worker uses 262,152 bytes for the proof tile and one entry or exit record occupies 4,100 bytes. The proof tile is scrubbed before use ends. The digest array and its result use 7,040 bytes, plus 2,176 bytes of expected roots including both empty states. These counts exclude code, scalar stack, interpreter and allocator overhead. The serving measurement records peak process RSS separately. All consumers must interpret the correct active type and scale.

## Reproduce

Run `bash verify.sh` to check the locked inputs, alphabet, rejection fixtures and the archived receipts. For a fresh numerical run, set MODEL to the checkpoint directory used by [the handoff](../response/handoff.py) and run `bash replay.sh`. The independent reference reads the BF16 stream separately from the single owner. The C implementation receives no reference arrays or clean checkpoint path. Each committed state gets a SHA-256 tree covering the three integer arrays, scale exponents and any side data. The checker also computes flat digests. A failed write or digest invalidates the owner. There is no fault-tolerant recovery after corruption.
