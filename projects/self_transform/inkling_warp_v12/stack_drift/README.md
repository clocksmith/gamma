# What survives after removing an earlier adapter?

Across **100 switches**, all eleven conventional floating update histories missed at least one clean destination and all six removals of H from HCV. Even the strongest conventional FP32 result left five BF16 source words wrong out of 21,233,664 on the final return. The FP32 rule with [local repair](../float_merge/PROOF.doc.jsonl) matched all 100 of its direct images, six removals and ten returns exactly. Its live array still costs 84,934,656 bytes, the same as a live BF16 array and a full BF16 backup.

The same experiment at two bytes per weight gave a larger residual. After estimating the original by subtracting the full displacement and rounding back to BF16 before each new installation, active FP16 left 46,864 original words wrong and active BF16 left 1,773,518. The earlier [two-byte code](../narrow_merge/README.md) matched its own rendered destinations on the same schedule. A separate recovery index can also retain the ordinary FP16 destinations without a saved matrix. Errors in word counts do not measure changes in model decisions.

## Why the history matters

Start from the real BF16 attention outputs of Inkling at layers 11, 17 and 23. H, C, V and D are four fixed prior adapters, including ones that failed their behavior tests. With no corrections and FP32 storage, removing only the old components and adding the new ones left 13,293,012 **FP32** words changed at the end. Projecting that same result to BF16 left 27 words changed. Rounding at each idle boundary instead left 15. Recomputing the whole displacement and rounding the inferred source before every installation left five. That last count was already five at the first return. It stayed at five on each subsequent return. A small observed count need not grow with the number of switches, and a small numerical error can fail exact restoration.

The [plan](PLAN.doc.jsonl) fixes the arithmetic of each rule. The [full tables](TABLES.doc.jsonl) include wrong counts after every ten transitions and worst absolute errors. The [source measurements](measured.json) include all masks, final hashes, direct hashes and per-layer counts. No method resets from a clean reference after a failed return. The FP32 repair uses a small number of nearby alternative outputs. It is compared to those direct values, never scored as bit-identical to unconstrained addition while active.

## Checking

The [locked program](https://github.com/clocksmith/gamma/tree/25a07bf4f7f5b57fcc5a8d28a6de41908338e73c/projects/self_transform/inkling_warp_v12/stack_drift) evaluates rows in 16-row tiles. This evaluator holds comparison tiles for all arms. It is not a serving-memory measurement. The C updating routines have no pointer to the original or direct destination after initialization. We checked the independent arithmetic on three full rows per site at every step, comprising 33,177,600 word comparisons. All 192 direct reference hashes, including 12 identities, agree with the earlier measurements. No inference, fitting, generation or reserved examples enter this test.

Run with a little-endian CPU, standard IEEE rounding, C11, Python and NumPy.

```sh
WITH_TENSORS=1 bash verify.sh
set -o pipefail
python3 -B ../response/handoff.py --send "$MODEL" | bash run.sh --stream > replay.json
python3 -B -c 'import json;a,b=[json.load(open(p)) for p in ("measured.json","replay.json")];assert a["sites"]==b["sites"]'
```
