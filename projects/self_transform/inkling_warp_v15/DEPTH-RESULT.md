# Four examples also fail at two passes

**With the same four examples, the full graph solved all 16 functions. Removing the last core visit left two.** The saved Q/K/V edit kept two different functions. Neither shorter graph is a usable replacement. The original three-pass prompting result remains the strongest quality control on this development task.

[Depth comparison](DEPTH-TABLE.md) · [Controls pinned before scoring](SMALLFIT.md) · [Recount](depth_report.py)

* Four examples at two passes finished every function. Only cloud and cotton parsed and both passed all 324 argument pairs. The saved edit passed amber and yacht. Even choosing the correct output from either on each request gives only four passes.
* All plain two-pass variants chose YES for every factual question, including the one without any adapter or demonstrations. The four examples were supplied for coding requests only. The factual controls measure the underlying two-pass graph separately.
* The three-pass and two-pass rows have matching request, prefix token and shared-prefix tree counts within each condition. Four examples needed 2,357 processed prompt nodes across three batches versus 1,048 without them across two. Single clocks with different continuations cannot establish matched serving savings.

The controls used 369.41 seconds including setup and recovery, one checkpoint and six CPU threads. All bytes and reference probe logits recovered. See [recorded events](receipts/ordinary01.jsonl). The [predictor results](SHORTCUT-RESULT.md) cover the remaining tests of this shortcut. No two-pass refit or speed qualification is warranted.

## One follow-up on saved outputs

Some prompted answers repeat an example name in the function declaration. Test whether that alone explains failure, without running the model again. For every completed answer with an opening brace replace everything before the first brace by `fn REQUESTED_NAME(a, b) `. Leave the body intact. Count correct names and example names, parse again and check all 324 pairs in the original evaluator. Give the same treatment to the plain and scalar Q/K/V exits and the angle predictor. Include unfinished outputs as failures. This is exploratory error analysis selected after looking at the produced text. No result changes the frozen native scores.

On the grading machine only, supply the private run parent to [header_check.py](header_check.py). It reads existing development outputs, ordinary prompts and keys, verifies their digests and exports counts and labels without program text. No blind reserve enters this analysis.
