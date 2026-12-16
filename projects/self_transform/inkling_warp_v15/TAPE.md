# A specialist chosen after the last state write

**Can a useful program act on the final three expert outputs already in the conversation cache?** This would let a peer adopt a specialist *after* receiving a prefix yet reproduce the pending logits of a run with that specialist selected at the beginning. Four-shot Hemlock is saturated. This experiment can establish feasibility or eliminate this placement, never confer a rung.

## Why three vectors are available

In the pinned CPU implementation the 48th visit ends with a four-tap convolution of expert outputs. The cache saves the last three raw inputs to this convolution in reverse time order. The fourth input is evicted. These three vectors are already available to an operation that reads them after that write. Changing the experts themselves would change this buffer. A later output correction can leave it intact.

Let h denote the unedited final 2,304-dimensional vector at a position before the vocabulary projection. Read the current and two previous 2,304-dimensional expert mixtures from history slot 191. Call these e0, e1, e2. Use zeros to the left of the input. For each of three components, compute the inner product of one read direction with each RMS-normalized source, dividing by 48. Combine these scores using learned scalar gates. Add this amplitude times an output direction times the RMS of h to the original h. Use epsilon 0.000001 inside each square root, split the byte codes by a common factor of 32, sum three components in order, and keep the standard capped output head.

| Arm | Sources | Bytes including header, gains and SHA-256 |
|---|---|---:|
| now | h | 13,876 |
| last | h, e0 | 13,888 |
| tape | h, e0, e1, e2 | 13,912 |

The strongest immediate alternative is a conventional rank-three readout on h. The second control adds present expert information. Only the third reads prior expert activations. These are **external** programs with no write to a checkpoint. Any equally placed external readout enjoys the same cache property. No claim of irreducibility or in-place speed.

## What equality means

For a fixed observed token sequence, each token’s entire state update is independent of the chosen program. Induction gives the same subsequent history under every program. For the pending distribution, retain h (9,216 extra bytes per live lane in FP32) and read the three existing vectors. Rerun the small correction and the vocabulary projection. Replaying logits costs a full output projection even when there is no replay of transformer blocks. A peer exposing no convolution state would have to pay for extraction or storage as well. This result would not make a user’s previously generated tokens disappear.

Verify this on the first three development prefixes jointly. Run the base and each packet independently from the beginning on the same CPU. On all four runs hash every allocated KV and convolution tensor, the position arrays, lengths and counters. Compare the cached h and recompute the logits of **all four** programs. Require exact agreement with the corresponding from-start run. Repeat after forcing the original base next tokens. Every arm also has to agree on the current expert history on prefill and the most recent expert vector at each decode step. No second resident checkpoint or concurrent full cache is required for this comparison. Transient gather and correction tensors, retained h, decoded vectors and training examples are separate costs.

## Frozen procedure

Use the [same task and grading separation](SMALLFIT.md) as the disjoint fits. Capture once on 16 training and four validation examples, using target_loss.trace and the unchanged CPU forward including the last causal convolution. Use its four lag indices for batched training. Every prediction observes just its own prefix. Record the five feature and target digests, bytes and capture time. Keep captures in memory only.

Use seed 151924 and the same eight shuffles of four fixed four-function batches in all arms. Read directions start as rounded normal codes of standard deviation 32, write directions as zero, gates as one divided by the square root of the number of sources. Require a neutral answer before training. Straight-through rounded signed bytes, clipping to ±127, FP32 gates clipped to ±4. Adam with epsilon 1e-9, steps 1 code and 0.04 gate, global gradient clip 1. Differentiate full-vocabulary capped cross entropy with the pinned derivative, checking against autodiff on each first batch. Select minimum validation loss at steps 8, 16, 24 and 32 with earlier ties. Reload only serialized packets for greedy evaluation. Recheck base logits and whole-model digest between arms.

Stop on a numerical or hash failure. Demand 12/16 native functions and all 15 base factual successes from a readout before advancing it. A tape-specific claim also requires at least two more native functions than both shorter controls at equal retention. If a cheaper control suffices, keep the cheaper control. No tuning on development. A full product test would require independently authored workloads with real switches and a stronger conventional frontier including activation-only readouts, prompt caching, ordinary code, retrieval and full or delayed attention corrections. Charge capture, learning, validation, installation, selection, context processing and replay.

Verify TAPE.sha256 and the [same worker inputs](MASK.md). Source the CPU launcher and run `python3 -Bu tape_fit.py NEW_DIR` with a fresh directory. Six threads, 100 minutes maximum, peak under 52 GiB, 4 MiB new disk ceiling. Grade privately on Mars. Save events, packets and scorecards, then run `python3 -B tape_report.py tape01`. This is a parallel scientific question about the location of an edit. It does not change any previous fit or threshold.

## Capture correction before training

The [first attempt](receipts/tape01.jsonl) stopped at the projection trace check on the first batch. The direct hidden-state call inherited the counts from the factual check. Clear the observation list before each direct call as the normal forward path does. Still require the exact seven projection calls afterward. Start tape02 in a fresh folder and substitute that name in the report command. All interventions, controls, costs and thresholds stay fixed. No training update or scored answer occurred in tape01.

Initial source revision e582529e481b7ef69aed12e00199e770ea064cd2. Its TAPE.sha256 file has digest a009060191dce36a2aa9e08aef639abde4ab86fc52c3a3c06e7754dba8e721d0. The failed runner log has digest f17f4017bbeb89cb7571c1e7e67960e04a0e152816fed5386c855523bb56ae01.
