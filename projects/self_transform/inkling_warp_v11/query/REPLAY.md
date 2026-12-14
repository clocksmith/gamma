# Replay the final-block comparisons

These are the two sequential studies of the output projection and the query projection of layer 23. Follow the [two-site instructions](../duel/REPLAY.md) for the environment, checkpoint, control runs and trained integer programs. Set TESTED to the absolute directory containing the completed signed study. Run each stage in a separate scratch directory with CONTROL, TESTED, MODEL and STUDY in the environment.

~~~sh
src="$STUDY/inkling_warp_v11"
mkdir paired && cd paired
bash "$src/coupling/stage.sh"
bash cs/start.sh
cmp verdict.json "$src/coupling/verdict.json"
export CS="$PWD"
cd ..
mkdir last-query && cd last-query
bash "$src/query/stage.sh"
bash query/start.sh
cmp verdict.json "$src/query/verdict.json"
~~~

Before continuing from any interrupted execution, verify the integrity of every complete record. The launchers fail closed on partial directories. The saved optimizer states do not permit resumption from an arbitrary iteration. Every training run uses all 48 fitting questions, each validation uses the same 32 public cases, and each unrelated evaluation uses all 16 control questions. Only one full-model process runs at a time.

QR01 uses separate query rounding. Read [the trial record](ATTEMPTS.md) for the earlier representation checks. Compare the unedited reference with the additional grid before attributing a changed decision to the ternary program. Keep the more expensive full-precision adapter and the activation equivalent in the comparison. A rotation applied directly to a query after the matrix multiplication has access to the same selected signs.

For a local recount with no checkpoint, use bash verify.sh in both committed directories. For gradient and numerical tests on generated tensors add WITH_TENSORS=1. An audit can cross-check recorded scores, timings, hashes and labels. It cannot establish that the reported logits match the deployed model on another host. The checkpoint and CPU libraries are needed for that comparison.
