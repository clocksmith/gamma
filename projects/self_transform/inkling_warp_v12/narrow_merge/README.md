# A two-byte live weight that returns to the original BF16 word

**All 100 switches reproduced all three direct destination hashes.** Six times we removed the first of three programs while keeping the other two. All ten returns restored every original BF16 bit at a fixed allocation. The three Inkling attention output matrices at layers 11, 17 and 23 occupied 42,467,328 bytes in total. The active type was FP16 and the starting type was BF16. Both use two bytes. There was no separate recovery stream or backup array.

This is a numerical experiment on real weights with four earlier rank-four adapters. Some of the adapters failed their own task tests. It checks neither logits nor four working skills. The scalar implementation is too slow for the 20 ms target. The median was **899.599 ms**, with 0 of 100 changes under 20 ms. Preflight and writing each cost more than 430 ms at the median. Cutting the verification cost alone would be insufficient. [All measurements](TABLES.doc.jsonl) · [Numerical plan](PLAN.doc.jsonl) · [Transition plan](BEFORE.doc.jsonl).

## The original bits matter

Ordinary conversion of the unedited projections to FP16 and back already misses **5,248** BF16 words. We always start with the actual checkpoint words, even on tiny values. A program computes a displacement and the ordinary rounded destination. If that destination has multiple possible sources, encode which one in donor positions within its row. A donor has only one possible source across both low-bit choices. Changing that bit cannot affect its inverse. Both donor positions and index lengths can be recomputed from the active words and the same factors. This is a reversible code on accepted rows, with some source information embedded in the active array. It uses an ordinary FP16 value at each location. [Construction and proof](PROOF.doc.jsonl).

| Delivery at the three sites | Covered combinations | Ordinary subtraction misses | Extra stream for exact ordinary results | Worst embedded error as % of intended motion |
|---|---:|---:|---:|---:|
| BF16, FP32 displacement | 0/15 | 7,557,220 | 67,682–202,307 bytes | Rejected |
| FP16, FP32 displacement | 15/15 | 277,121 | 3,427–10,250 bytes | 2.0854% |

The coverage column refers to our embedded code. Every conventional output was recoverable with the index alternative. Each row of the table includes 318,504,960 word applications over the same original weights in 15 combinations. Across the FP16 combinations, at most 41,166 low bits changed in one state and the maximum increase in relative movement error was under 0.010 percentage points. Even the tightest FP16 row had 2,948 spare carrier bits. BF16-only delivery lacked space in 98,098 of 103,680 rows and failed on all combinations. The live runner checked one such refusal before starting its accepted moves.

## Memory comparison

| Representation of three sites | Live bytes | Additional recovery storage |
|---|---:|---:|
| Unmerged BF16 | 42,467,328 | 0 |
| BF16 with original copy | 42,467,328 | 42,467,328 |
| FP32 with original FP32 copy | 84,934,656 | 84,934,656 |
| [Promoted BF16 in FP32 with local repair](../float_merge/README.md) | 84,934,656 | 0 |
| FP16 with conventional index | 42,467,328 | 3,427–10,250 |
| FP16 with embedded bits | 42,467,328 | 0 external |

The live program uses an additional 1,032,192 bytes of factors, 67,216 bytes of row workspace, 1,536 bytes of expected digests before object overhead, and a small state index. The four packet files add 192 header and checksum bytes to the raw factors. Peak measured RSS was 75,022,336 bytes including Python, loading and verification. Registry creation and the earlier oracle run are separate costs. The live process imported no backup arrays. The conventional index is small enough that runtime workspace can outweigh the saving. The unmerged branch already needs no extra recovery storage. A runtime that duplicates types, re-packs weights, or holds a persistent decoded cache must count those bytes separately. These measurements establish no whole-model speed or memory advantage.

## Reproduction

Use Python, NumPy, a little-endian CPU and a C11 compiler supporting IEEE binary16. The recorded machine used macOS arm64 and NumPy 2.2.3. The numerical core and [enumeration checks](challenge.py) were locked at [78f70fd5c](https://github.com/clocksmith/gamma/tree/78f70fd5c1eeb4418259e8c0805da4832e9d61b7/projects/self_transform/inkling_warp_v12/narrow_merge). The [direct hashes](direct.json) were committed separately before the [one-buffer runner](live.py). It preflights the full set of 6,912 rows before the first write and holds exclusive access. [Raw trace](moves.jsonl) · [Independent accounting](audit.py) · [Results](summary.json).

```sh
set -o pipefail
WITH_TENSORS=1 bash verify.sh
python3 -B ../response/handoff.py --send "$MODEL" | bash run.sh --direct > direct-again.json
python3 -B ../response/handoff.py --send "$MODEL" | bash run.sh --stream > moves-again.jsonl
python3 -B - <<'PY'
from audit import read, check_direct, check_moves, require
import json
x,y=read("direct.json"),read("direct-again.json")
for k in ("roots","sites"):
    require(x[k]==y[k],k)
print(check_moves(y,[json.loads(l) for l in open("moves-again.jsonl")],check_direct(y)))
PY
```

Each input stream is private and contains weights. Do not archive it. Replaying does not require generating text. No reserved requests are opened.
