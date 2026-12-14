# Repeating the local AntiLoop diagnostic

Run **bash verify.sh** in this directory with standard Python and shasum. This independently parses the histories, tests the progress labels and both gates, checks the stored pins and recomputes all scores. **WITH_TENSORS=1 bash verify.sh** additionally exercises the actual edits, failures and undo on a synthetic projection using PyTorch and NumPy. No model download is needed to audit the counts. Authenticating the argmaxes requires a model replay.

The tool histories are strings. Nothing in the procedure calls an external tool on behalf of the model. The public adapter transfers as configuration and a hash-checked numerical file. The model does not read executable instructions from that repository. Use the [CPU reference environment](../duel/REPLAY.md), its pinned checkpoint and an empty scratch directory with at least 55 GiB of available memory. Set STUDY to the absolute path of projects/self_transform and MODEL to the checkpoint directory. Run in Bash.

    src="$STUDY/inkling_warp_v11/loop_decision"
    bash "$src/stage.sh"
    bash paired/start.sh --public-factors
    python3 -B loop_judge.py observed end | cmp - observed/verdict.json
    cmp observed/verdict.json "$src/observed/verdict.json"

The launch script compiles the same CPU kernels as the paired studies. It reconstructs the exact prompt prefixes and token IDs from the [message layout](loop_inputs.py), checks the resulting commitment against [input.json](input.json) and applies a 59 minute limit to the numerical process. The loader checks the full checkpoint metadata. On the numerical host use sha256sum and run all three lock checks from start.sh. The portable source-tree verifier checks the local paths from which those files are staged.

The grader uses the entire unabridged command for successful continuation and only the text marker for stopping. It reconstructs trajectories from the four actual replies, compares literal alternatives and checks isolated first-token decisions. Exact command verification by prefix replay is meaningful up to and including the first mismatch. It does not imply that the displayed alternatives following a mismatch were emitted by the model. Filtering any history on model behavior would invalidate the protocol.

At each gate the model process invokes the separate grader on the saved receipts. The first gate requires two extra complete pairs and two extra correct decisions with no increase in missed progress. The second requires an ablation loss of a pair and a decision. Any enabled replacement arm must use the same 100 unaffected adapter projections, even when that hurts. Its digest and reversal cover all 176 quantized attention projections and their scales. No claim of recovering unquantized weights follows.

The supplementary action constraint and template inspection are retrospective checks. The published tokenizer pin is in input.json. With Jinja2 3.1.5 and a local copy of the pinned chat_template.jinja, run `python3 -B format_audit.py --template /path/to/chat_template.jinja | cmp - template.json`. This matches the template digest before reading it as a template and removes the two generation loss-mask annotations. Run `python3 -B format_audit.py | cmp - conditional.json` for the two-choice counts using only the archived scores. The full-vocabulary table and launch gate remain unchanged.
