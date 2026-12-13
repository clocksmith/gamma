# A different representation after the paired contrast miss

Development test on the same known 12 records. Fit a two-entry dictionary by
unanimity from the four examples. Use the existing input vectors for approved
and denied as semantic anchors. Exchange each tag's actual embedding row with
the corresponding anchor in GPU memory. No edits to the output readout.
Use a pinned 52-byte program with two swaps. No off-packet fitted basis.

The control substitutes the same words in the user message. Wherever only
the source tag is affected, the two methods should be equivalent through
the prompt. A generated token in the permutation would also change later
decoding. Test the reverse collision by giving the model the anchor words as
tags before and during editing. Check arithmetic retention and reset.
Reject if a single affected row fails to swap or restore exactly. Compare
full labels with base, examples, dictionary and text substitution. Count all
timing for preparation, row exchange, verification and restore separately.
No gradient search, prompt changes or additional alias choices after results.

An informative program must solve at least three additional pairs with no
increase in wrong NO and retain the arithmetic probes. Only then evaluate
composition on new pairs. Report reverse collisions even on success. A tie
with a cheaper deterministic router or text substitution earns no novelty
promotion. Do not call this autonomously learned editing.
