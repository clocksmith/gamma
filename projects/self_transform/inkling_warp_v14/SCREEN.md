# ST14 | Does the original layer diagnostic survive matched quantization?

This is a development replication on real BF16 matrices and synthetic features. It earns no generation claim. Keep the original ST13 files untouched. Reference source for the earlier local experiment has SHA-256 2e083890f8065cd348f0592c542274aac6bbf0d8f72ff757a1d9f9225e774004. The historical binary used for its published numbers is unknown.

* Use L11 key and router, seeds 10 through 12. Recreate the old 64-class inputs, orthogonal readout, splits and retention controls. At each learning rate run 150 Adam updates, then choose by validation cross-entropy plus squared relative drift. Only then score the held-out synthetic rows. Compare all arms over the same splits. Report every seed, including failures.
* Recreate the old post-training quantized rank-four and wave fits. For the identical wave fit score both scale conventions with the pinned Q38 C kernel. Independently check every changed word with the integer reference, forward displacement and exact FP32 and BF16 undo. A successful inverse alone means nothing about update size.
* Fit rank-one int8, rank-four two-bit, VeRA, clipped linear lifting and sinusoidal lifting with quantization during training. The loss uses continuous shears and quantization with a straight-through gradient, then evaluates C11 rounded integer edits. The comparison is on coefficient budgets, excluding metadata, and tracks drift separately from classification.
* Real specialist distillation, whole-model switching and generation are separate runs. No prior blind case is used.

The first attempt (4b400a768) stopped on a range rejection at L11 key, seed 10, REAL. Record rejected selections and the independent peak, require an unchanged digest and continue with the other arms. No replacement fit or score for a rejected selection.
