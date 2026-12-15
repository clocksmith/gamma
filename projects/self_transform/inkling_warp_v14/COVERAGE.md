# ST14 | Are the teacher sites sufficient?

The complete teacher reached 15/16 but its 72 compressed Q/K/V responses failed to produce native Hemlock with either the shared wave or two-bit LoRA. Compression is only one possible explanation. The teacher also changes 72 other attention matrices, 24 layers of experts and the output vocabulary.

This is a diagnostic planned after those two outcomes. Keep the development prompts, independent interpreter, factual probes and loaded teacher identical. No training. Use the original full-strength LoRA factors for these masks.

* Keep only Q/K/V across 24 layers, the exact support of the fitted student. This is a same-site teacher comparison. A trained program could use the sites in another way.
* Keep everything except Q/K/V. Compare to the first mask and full teacher.
* Keep all six attention updates per layer and suppress expert and vocabulary updates. This separates missing attention terms from other missing terms.

Zero only the second factor of disabled contributions. Keep the same graph, per-token product count and application order. First require the complete teacher to reproduce its reference factual digest, then verify that suppressing everything returns the unedited factual logits exactly. Restore the full teacher after each mask, remove it after all three and verify base model and logits. Publish every result. These masks do not isolate interaction terms, measure adapter costs, qualify a reserve or replace the original controls.
