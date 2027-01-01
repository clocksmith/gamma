# Replacing two projections reproduced the same mistakes

With the full public [AntiLoop adapter](https://huggingface.co/Chris0105/Inkling-2-Mini-AntiLoop-LoRA/tree/a530cd43104fd80b6759d48cd582a4430c3810ee), Inkling 2 Mini answered **13/16** parcel cases exactly. The base answered **15/16**. Removing the two output updates at 17 and 23 **increased** the adapter's score to 15/16. The [positive-control condition](PLAN.doc.jsonl) failed on both counts. These are development messages about dispatching parcels. They do not evaluate the publisher's own tasks.

The reversible Cayley program reproduced all 16 three-token continuations of the full adapter. So did trained translation, the fixed four-bit rank-eight control and the program with its learned angle set to zero after fitting. Trained translation was closer in mean logit-distribution divergence. Computing the same lifted changes on every read matched the in-place outputs and full logit digests. We have no evidence of a behavioral benefit from the rotation, writing the changes in place, or this particular compression over competing representations.

[All scores, costs and hashes](TABLES.doc.jsonl) · [Inputs and event annotations](turns.json) · [Decision checks](turn_score.py) · [Individual comparisons](observed/verdict.json)

## The four changed continuations

| Request | Base | Full adapter and all four substitutions | Consequence |
|---|---|---|---|
| 03 | Ask first, then stop | Ask first, then newline | Correct content, lost exact termination |
| 08 | Try again after | Bay A, then stop | Corrected a wrong answer |
| 12 | Try again, then stop | Try again, then newline | Correct content, lost exact termination |
| 13 | Ask first, then stop | Try again after | Missed a required clarification |

Counting the first two tokens alone gives 15/16 for every arm. Both the identity of the error and willingness to ask for clarification changed. These cases are observable in the [raw base](observed/base.json) and [teacher](observed/teacher.json) records.

## Scope of the inverse

Only two of the 120 projection updates were replaced. Each replacement cost 21,760 bytes. All other 118 factor pairs remained unmerged. The Mac fitter and Jupiter CPU produced identical packets for every learned or reference function checked at both sites. Four in-place variants each passed preflight, changed exactly the intended two projections, restored all 176 quantized projection and scale hashes and returned to the starting state. No saved original projection or dense update was used for inversion. The original BF16 values had already been mapped to the grid. A full unadapted generation replay also matched hidden and vocabulary hashes after removal. A verified reversal of the complex pair took 1.137 s on one measurement including the full set of hashes.

## Replay

Run **bash verify.sh** here for model-free scoring, including the choice rule from [the earlier weight study](../complex_lora/README.md). Use **WITH_TENSORS=1 bash verify.sh** to add the tensor tests. Run the separate [public adapter test](../peft_live/REPLAY.doc.jsonl) to reproduce the common quantized state first. To repeat generation use a new empty directory, the same pinned checkpoint and environment variables STUDY and MODEL as in that test.

~~~sh
src="$STUDY/inkling_warp_v11/complex_turn"
bash "$src/stage.sh"
bash turn/start.sh --public-factors
python3 -B turn_score.py observed . |cmp - observed/verdict.json
~~~

The staged directory includes the public adapter manifest. The checked-in verifier uses the absolute study path to locate the corresponding sibling inventory. The decoder makes three fresh greedy choices with full prefix recomputation for every prompt. This measures a short causal sequence, without a cached decoding speed claim.
