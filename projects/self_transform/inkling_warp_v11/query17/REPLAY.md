# Reproducing the site intervention

Use `bash verify.sh` for model-free checks against the [output controls](../duel/PLAN.md). With PyTorch installed, `WITH_TENSORS=1 bash verify.sh` additionally exercises a generated three-pass attention graph and a complete miniature training and deployment run on arrays with the real two matrix orientations. The fixtures verify actual tensor effects, both component ablations, rejection before a second-site overflow, rejection of a tampered logit, and inversion. They provide no model scores or performance estimates.

To fit with the pinned Jupiter CPU reference, first [replay the controls](../duel/REPLAY.md) and keep their folder. Use these commands in a new empty working directory under the same system setup.

~~~sh
export STUDY=/absolute/path/to/gamma/projects/self_transform
export CONTROL=/absolute/path/to/controls
export MODEL=/absolute/path/to/inkling-2-mini-text-bf16-af32
src="$STUDY/inkling_warp_v11/query17"
bash "$src/stage.sh"
bash intervention/start.sh solo-S2 binding-S2
~~~

Each cohort must reproduce the output adapter's full fit receipt before its order trigger can be evaluated. Additional arguments in the frozen order allow the previously eligible public tasks. The query reuses the original source before the normalization step and fits with every downstream path active. Only the first unedited 17 blocks are cached. The terminal site and the training schedule are unchanged. After fitting, Q801 stores one 32-byte header, two 21,520-byte factor segments and one 32-byte digest. Each segment holds four signed int32 multipliers and 21,504 signed byte coefficients. No scale or source row needs to be re-estimated on undo.

The preflight rereads every row chunk before any program write. A second pass commits the accepted change. The single writer needs exclusive access. The SHA checks include both integer arrays, row scales and refreshed FP32 views. No clean weights are used to invert. This remains a multiple-view CPU reference and cannot establish device or crash-recovery behavior.
