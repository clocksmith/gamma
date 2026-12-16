# Switching the final correction leaves the same field errors

**Even a chooser that knows the next correct token and can use any of four output edits or the base model only gets 37 of 64 complete paths.** The [screen requires 40](FORKS.md) from a single edit with fixed on and off choices. Its best setting reached 25, one more than leaving the same edit on. Stop switching these programs by stage.

[Full comparison](FORKS-TABLE.md) · [Original programs](CALL-FIT-RESULT.md) · [422 decisions](receipts/forks02.jsonl)

## Where the error starts

The strongest standalone correction made its first wrong choice at a field name on 23 of 40 failed paths, while choosing a copied token caused four first errors. With every prior token supplied, it selected 135 of 143 required value tokens, 78 of 114 field-name tokens and only 18 of 28 separators that required a choice. It stopped correctly in 21 of 25 end decisions. Treating all missed field names as copying errors would target the wrong part of generation.

The strongest single setting left this correction off when beginning a value. It still applied it when choosing the operation or a name, extending a phrase or closing the field. One rule must handle all legal continuations at that point. Using the nature of the next correct token to switch would leak the answer.

With no correction, 60 of 64 paths kept each required choice among the four highest scores at its own correct prefix. The best such count across individual programs was 61. This gives a reason to test the [evidence from possible later words](POTENTIAL.md). It cannot establish that a four-way beam keeps 61 paths or knows which one to return.

## Replay and cost

The first invocation used a relative path. Model setup changed the working directory and the packet lookup failed before any validation score. The incomplete runtime log has SHA-256 6c9d5217c4d9627337306f4c8138847b29b01ec02afe0e3b8eb8aeb1b3c55e92. The retry used absolute paths for the same inputs with unchanged code, now under forks02. Use `python3 -Bu forks.py "$PWD/desks.json" "$PWD/../choice01" "$PWD/terminal.selection"` under the pinned worker and `python3 -B forks_report.py forks02` for the public recount.

The successful six-thread CPU capture and checks took 214.32 s and peaked at 20,777,380 KiB. This excludes the failed startup. All 18 sets of feature and target digests, all original top-one counts, the model digest and the factual logits matched. The result reproduced twice. No new development generations, fresh tests or reserved data entered this diagnostic.
