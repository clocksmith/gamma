# From true recurrent gradients to discrete instructions

Generated tests only. Across 60 cases the tiled implementation reproduced all deployed words of the C [paired map](../lifts/README.md), including signed zeros and ineligible coordinates. The largest discrepancy between the derivative of a continuous model of the transform and its central directional difference was 2.12 × 10⁻¹¹ with the stated normalization. The derivative used during actual discrete fitting differed from that continuous reference by up to 3.87% in relative norm. It is an estimator. The discrete map itself is locally constant between changes of integer values.

The [graph interface](backprop.py) exposes one leaf for each physical projection. The independent sum check forms each occurrence's local gradient from its activation and cotangent. We verified the three-plus-three-plus-one schedule on a generated tied graph, exercised both full and quantized adapter training, and applied, differentiated and reversed all five operations using the actual CPU kernel on 96 × 3,072 arrays. These checks authorize a real model gradient comparison. They establish no application advantage.

A serialized three-site adapter uses 258,096 bytes in FP32 at rank four and 32,352 bytes at rank two with signed-byte factors. The latter count includes twelve FP32 scales. Both include 48 bytes for a checkpoint tag, header and digest. Unmerged computation materializes FP32 factors even for the byte adapter. Only the paired programs write the authoritative matrices.

Run **WITH_TENSORS=1 bash verify.sh** with PyTorch, NumPy, a C11 compiler and the earlier source tree. The independent image comparison uses generated copies. In the training path the original numerical arrays are recovered by executing the inverse. The separately allocated adjoints and tile intermediates count toward training space. They cannot recover the original values and are never passed to the inverse.

[Registered test](PLAN.doc.jsonl) · [Checks](checks.json) · [Rounding and derivative](derivative.py) · [Task test](../service/PLAN.doc.jsonl)
