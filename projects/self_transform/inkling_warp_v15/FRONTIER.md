# Does the whole prompt need the third visit?

Dropping a recurrent visit throughout generation [lost almost every correct answer](SHORTCUT-RESULT.md). Here each generated token and the last prompt token always receive all 48 blocks. The earlier prompt can take a different path because its outputs are never returned. The question is whether the *history* it leaves is good enough for full-depth reading.

## Change

Give earlier prompt tokens the prelude, two core visits and the full coda. In later three-visit decoding, keep their keys and values from the second visit available to both the second and third visits. The suffix writes separate keys and values for these visits. Use the shorter prefix's coda slots for the full coda. This approximates both the missing visit and its influence on the coda. It does not reconstruct the exact full-depth state. No weights move. End the request by discarding its private history and removing any binding. Check the complete model and factual logits after every arm.

In [the CPU reference](history_share.py), each of 12 shared positions saves two FP32 arrays of eight 128-wide heads per allocated earlier position per lane. This gives 98,304 bytes per position per lane before subtracting the eight-byte boundary per lane. Keep distinct recent convolution buffers, initialized to the second visit's three cached rows. After four full-depth tokens the old rows can no longer enter a new convolution directly. This does not remove their indirect effects. The ordinary attention gather needs a temporary and the split implementation additionally copies a suffix on each read. Account separately for persistent tensors, transient memory and time. No device speed follows from the storage reduction.

Before scoring, require equal attention and convolution results against independent copies on unequal synthetic histories and a shrinking live set. Also require equal full logits on three real factual prompts and the next forced continuation on two surviving lanes. The copy control duplicates the **approximated** history, never the model.

## Six fixed conditions

Test the saved Q/K/V sidecar and the original four demonstrations separately. For each, split the prompt one token before the end and retain all three early visits as a control. Then try two early visits with either the final token or the final four tokens processed at full depth. The short path alone changes. Use the original development prompts, examples and scorer. The factual probes use the same depth schedule with no examples. Record the cost of computing even the discarded early logits, the number of block rows after trie sharing, all generated tokens and the allocated history. Hold the normal token limit at 96.

An eligible variant must retain **every** previously passed function for its condition and all 15 factual answers. Its split three-visit control must reproduce the original success set and facts. Compare with 15/16 for the saved edit and 16/16 for the demonstrations. If both shorter implementations fail a family, stop it. If one survives, require new-task checks and randomized end-to-end measurement against the strongest matched cache, compressed KV, warm examples, conventional prompt processing and sidecar rivals before claiming efficiency. Charge the cost of the suffix and the cache lifetime. A general depth saving available equally to all is a serving result, with no evidence for a special benefit of self-editing.

## Run

Check FRONTIER.sha256 and the worker dependencies in SHORTCUT.sha256, MEDIATION.sha256, CPU.sha256 and MASK.sha256. Use one six-thread worker, one model, under 52 GiB and 45 minutes. From the pinned environment run `python3 -Bu frontier.py NEW_DIRECTORY`. Grade the six prediction files on Mars only and run `python3 -B frontier_report.py frontier01` with the event log and scorecards. No fitting or reserve input.
