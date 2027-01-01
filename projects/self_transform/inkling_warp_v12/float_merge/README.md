# How many bits does the ordinary inverse actually need?

**On these Inkling projections, the conventional FP32 merge can keep every output unchanged and recover the BF16 checkpoint with 0 to 27 extra bytes per active set.** Counting a second FP32 projection as its only alternative would substantially exaggerate the value of removing a backup.

| Inverse on 15 combinations | Missed starting words | Conventional FP32 outputs changed | Recovery bytes per state |
|---|---:|---:|---:|
| Subtract again | 4,714,604 | 0 | 0 |
| Subtract and round to BF16 | 22 | 0 | 0 |
| Index into all possible starting words | 0 | 0 | 0–27 |
| Local repair | 0 | 22 | 0 |

Four previously trained rank-four programs give 15 nonempty subsets and 318,504,960 word applications at three attention output sites, layers 11, 17, 23. Repeated applications to the same weights are dependent. This is an arithmetic test. Several programs failed on their original tasks. No four-skill result follows.

The [rule](PROOF.doc.jsonl) detects a failed round trip before committing. It assigns each exception a nearby FP32 value that could never be an ordinary merged result. Ten combinations needed at least one repair. The maximum was four, or 0.1884 per million words. Across all states the local RMS error was at most 3.33 × 10⁻¹⁰ and below the fixed-grid error in every case. The maximum pointwise error reached 1.46 × 10⁻⁶. This meets the [numerical criteria](PLAN.doc.jsonl). Much larger errors are possible. On the [stress test](finite.json) of all 32,514 source words against 2,536 chosen shifts, all inverses were exact and the worst change was 0.01404. We did not enumerate all FP32 shifts.

The index alternative uses a total of 76 information bits over 37 ambiguous words across these 15 states. A word may have multiple possible sources even when the nearest-source rule guesses correctly. We pack per matrix, round each nonempty stream to a byte and charge an eight-byte length. This is an achievable upper bound given the reduction order and source alphabet. The local method saves this small stream at a small fidelity cost. The conventional method preserves the exact sum. Neither is known here to improve an answer.

## Memory, timing and reproducibility

All four methods need the same weights in FP32, **84,934,656 bytes**, equal to a 42,467,328-byte BF16 array and one full BF16 copy. An unmerged branch can keep just the BF16 array. Four stored adapters use 1,032,384 bytes including their framing. The scalar inverse needs no backup of the weights. The numeric comparison intentionally uses reference tiles, several 96-row work arrays of 1,179,648 bytes each and separate digest contexts. It recorded 168,656,896 bytes peak process RSS on macOS, including Python. The 7.44 seconds to compute all checks on one CPU thread exclude the 16.43-second source transfer. Neither is a switch benchmark. The [two-byte experiment](../narrow_merge/PLAN.doc.jsonl) tests whether the storage cost can change.

The [arithmetic freeze](https://github.com/clocksmith/gamma/tree/669038b6f97f3768a2f7cdaf5524cf965e85f80f/projects/self_transform/inkling_warp_v12/float_merge) precedes the numerical run. The independent 48-row calculation with FP64 offset arithmetic matched all 90 direct and repaired destination digests. The [receipts](measured.json) include each matrix's starting and restored word digest. [Tables](TABLES.doc.jsonl) · [Summary](summary.json) · [Independent check](check.json).

Use a little-endian CPU, IEEE rounding to nearest, C11, Python and NumPy. The recorded run used NumPy 2.2.3. With the provisioned checkpoint, stream the unmodified projections, keeping the matrix bytes out of the repository. Timing and RSS vary by host.

```sh
set -o pipefail
WITH_TENSORS=1 bash verify.sh
python3 -B ../response/handoff.py --send "$MODEL" | bash run.sh --stream > replay.json
python3 -B -c 'import json; a,b=[json.load(open(p)) for p in ["replay.json","measured.json"]]; assert a["states"]==b["states"] and a["root"]==b["root"]'
python3 -B ../response/handoff.py --send "$MODEL" | python3 -B audit_float.py --stream | cmp - check.json
```

The test covers one numerical convention and a known BF16 alphabet. [PEFT documentation](https://github.com/huggingface/peft/blob/main/docs/source/package_reference/lora.md) warns about requantization during unmerge. [A report on BF16 LoRA drift](https://github.com/huggingface/trl/issues/6688) gives a different low-precision example. We do not infer how those libraries accumulate the four packets here.
