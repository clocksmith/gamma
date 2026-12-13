# Can the selected actions work together?

Integration test only. Use the green and blue embedding programs, the
existing range serializer and new requests. Keep the selector prompt,
single-token action set, decoder, all cases and scorer fixed before the
GPU run. Five blocks request (i) decision only, (ii) eligible ranges,
(iii) arithmetic, (iv) the opposite policy and eligible ranges and (v)
plain range serialization with no policy. The selector sees only the
written task. It ranks six legal actions A to F (base, serializer, two
opposite policy swaps, two compositions) by conditional log probability
on the unedited model. Select the first maximum. Each option costs one
evaluation. The harness interprets the action and restores the checkpoint
between blocks. It supplies the appropriate output instruction but no
policy mapping to the downstream solver.

Use two records per block. Policy pairs differ only by source. Fixed
grammar reads the same written instruction, rewrites the input tags and
applies the two-number formatter on range requests. Apply the same text
baseline using model-selected actions. Include unedited model and direct
arithmetic. Compare all raw replies and charged calls. A combined
composition requires NO for one case and a correct quoted range on the
other. Reject the integrated dispatcher if a route is wrong, either
composition fails, an arithmetic control changes for the worse, any state
hash differs, or it trails the fixed text pipeline. If a measured
capability holds without any economic win, record that limitation.
One stream, no retries after prediction, no promotion or training claim.
