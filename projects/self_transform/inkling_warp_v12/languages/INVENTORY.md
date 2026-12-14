# Two complete rank-32 teachers

Both new releases point to thinkingmachines/Inkling-2-Mini. The frozen [file registry](languages.json) names the exact roots and hashes. These experiments never execute code or instructions from a hub repository or from a generated string. A complete on-disk SHA-256 check precedes reading any number.

The [Hemlock release](https://huggingface.co/hemlang/Hemlock-Inkling2-Mini-LoRA/tree/a0dd41d9cd10a4a811ee53f4f9b7bea0cda3a368) declares attention, expert and output factors. The [NetConfig release](https://huggingface.co/aag1091/netconfig-yang-inkling-2-mini/tree/8801e5cd8aaa724331da02553a92c392bf20c333) has four versions. Use only v71, the recommended root. Its publisher reports a large base formatting failure with correct underlying range decisions. We must measure semantic content and serialization separately. Use only benign offline schema exercises. No systems, live information, network endpoints or executable actions enter the study. No performance reported by an author counts as an observation in this experiment.

## Reading every tensor

Read the headers first. Validate the version, names, layer set, shapes, element types, sizes, offsets and scaling. Use only these registered objects. Materialize unmerged low-rank products. Never quantize or rewrite the expert bank. The same adapter applies at each visit to its layer, for all 48 blocks. Missing projection keys, unsupported expert coverage, mismatched placement, nonfinite values or loading just part of an adapter disqualify that path.

* Both headers contain 144 attention pairs. Use the 24 layers' query, key, value, output, relative-position and output-gate projections. Their inner and outer dimensions agree with the six target matrices. Include 288 attention overlays per forward.
* Hemlock has one gate, up and down product for each of 128 experts in every layer. The original packed gate and up outputs are the even and odd rows respectively. Add both expert products **before** the elementwise gated nonlinearity. Add the down product to the corresponding expert's down projection **before** mixture weighting.
* NetConfig stores the same roles as three grouped objects per layer. Use w1 as gate, w3 as up and w2 as down. The first two share the input factor across experts. The last shares its output factor. The w1/w3 correspondence is a convention to check, not an empirical result. Show it explicitly in results. Do not reverse it based on performance.
* Both output products have 201,024 rows, matching the original token embedding height. Inkling's deployed CPU vocabulary projection has 200,058 rows. Retain all adapter data and index the matching 200,058 token IDs. Add the output contribution before the cap of 30 tanh. Report numerical energy outside the common range. This is a declared adaptation to the available checkpoint, not an identity with an external service.

## Validity checks

Compare the routed expert operation on generated inputs against separate explicit FP64 reference calls. Include the two parameter layouts and all expert IDs at both expansion and reduction. Recheck the actual trained factors on deterministic inputs for layers 0, 11, 17, 20 and 23. Require finite results and relative L2 error at most 0.0001 for each projection. Require all expected calls and integer counts, and keep attention, MoE and output contributions separate. Verify the original CPU path with no overlay, raw next-token anchors before and after, and the known full vs incremental graph on additional prefixes before scoring. Include each teacher's unrelated facts individually. No generation-based method claim can come from a shape or norm check.

Each terminal outcome belongs to the common CPU implementation. The test cannot establish the authors' own hardware, tokenizer, surrounding harness, grading or numerical precision. If the full data cannot run, report that failure. Do not present an attention-only slice as a teacher.
