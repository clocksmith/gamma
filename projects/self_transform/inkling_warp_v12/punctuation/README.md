# Why did Inkling switch from a colon to a comma?

Removing either the turn or the waves from the [fitted edit](../generation/README.md) cost one function. Both failures began after `fn paddle(a`. That looks like an interaction. A follow-up on the same eight development requests finds a simpler explanation. **Two individually insufficient changes add up to a win.** The nonlinear interaction of the changes inside the edit was unnecessary for the token choice.

## Reconstructing the decision

We fixed the context through the first argument and compared all 200,058 next-token scores. In each of the four observed conditions the forced winners reproduced the earlier free choices on all eight requests. The comma and colon were the two leading tokens for paddle. A positive gap favors the comma.

* S keeps both signed shifts and disables the remaining terms. It favored the colon by 0.22266. Restoring just the turn, R, cut the deficit to 0.04875. Restoring only the waves, H, cut it to 0.07464.
* Adding the two score changes to S predicts **+0.09928**. Concretely, we added the logit vectors of R and H and subtracted that of S. The winner is already the comma, even before giving the model a chance to respond jointly to both changes.
* Performing this addition instead on the weight images and running a fresh forward pass gave **+0.07597**. The difference of −0.02331 measures the downstream response beyond adding scores. The actual composed edit gave **+0.07631**. The remaining difference of +0.00035 measures the contribution of composing the transforms inside the weight update. Values are rounded independently.
* A separate shift fitted to the training data also chose the comma. Merely enlarging S to match the combined movement at each layer gave **+4.34362**. Its whole-function performance and retention were not measured here.

All three alternative constructions predicted the same unrestricted winner as the full transform on **8/8** forced contexts. They need not agree elsewhere. On pencil the difference between composing and adding weight changes was −0.04225 while the full gap remained +0.49769. The [full table](TABLES.doc.jsonl) includes every measured gap and every winner. The [original plan](PLAN.doc.jsonl) makes this a post hoc diagnostic. No new function, statistical win, or advantage over LoRA follows.

## What was installed

S, R, H and the complete program ran in place and reversed to the same FP32 words at all three layers. The full model matched its opening hash at exit. The scaled and additive counterfactuals were **virtual**. During each affected multiply the comparison harness allocated an extra 28,311,552-byte FP32 image, plus tiles and arithmetic scratch. That image is discarded between calls. It was never used for rollback. We do not claim that adding two nonlinear maps gives another invertible one. The virtual complete edit matched the installed projection digests and every logit exactly, including through recurrent reuse.

This six-thread CPU session took 406.42 s and reached 28,552,296 KiB maximum RSS. It reuses known requests. See the [event log](cue-log.jsonl), [arithmetic check](images.json), [intervention code](intervene.py) and [independent scorer](judge_cue.py).

## Replay

Run `bash verify.sh` here to recompute the comparison from the retained winners, scores, per-site images and hashes. With the original model, `WITH_MODEL=1 MODEL=/path/to/model bash verify.sh` independently recomputes every weight image using the C path and a 96-row working tile. The public summaries cannot reconstruct the unpublished logits from their hashes. To reproduce full-vocabulary comparison and precedence, complete the [generation replay](../generation/REPLAY.doc.jsonl) first. Keep the unmodified private traces in the same directory. Set STUDY and MODEL as before and run

~~~sh
d="$STUDY/inkling_warp_v12"
bash "$d/punctuation/stage.sh"
bash punctuation/start.sh --cue
python3 -B judge_cue.py cue-run functions-run images.json |cmp - cue-score.json
~~~

Only compare times on the same machine. This study neither fits a new program nor reads reserved requests.
