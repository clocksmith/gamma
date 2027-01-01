# Self-Transform on a resident Inkling 2 Mini

Part of the [one working manuscript](../manuscript/README.md). The [frozen optimizer release](../../../docs/papers/self-transform-matched-state/README.md) is a separate historical snapshot of the same research. The question common to both experiments is what the new mechanism adds when a simpler method gets the same chance to improve.

## Results by question

| Question | Evidence | Scope |
|---|---|---|
| Is there a teacher worth imitating? | [Code likelihood](teachers/README.md), [whole turns](turns/README.md), [native languages](languages/README.md) | The full public Hemlock adapter gave 16/16 correct native functions. An external translator recovered 15 from the original model. |
| Can the reversible program reach the teacher? | [All methods](generation/TABLES.doc.jsonl), [examples and implementation](generation/EXAMPLES.doc.jsonl), [one changed token](punctuation/README.md) | On eight other development requests, 4,092 bytes suffice for 8/8. The two-bit LoRA at that size, ordinary shears, rank four, full teacher, four examples and translator also reach 8/8. |
| What happens under the original 512-byte target? | [Thirteen separate 492-byte fits](micro/README.md) | All missed the first token on all eight language requests. The arithmetic remained recoverable through translation. |
| What can the discrete language represent? | [C instructions](lifts/README.md), [real example](example/README.md), [gradients](learn/README.md), [rank](siblings/README.md), [trained rank](generation/README.md) | Turns and bounded sine lifts can give high-rank changes. The frozen ablations and independent fits distinguish reliance on a term from superiority of a family. |
| Do separately fitted skills work together? | [Banking](service/README.md), [executable policies](workflows/README.md) | Neither original banking instructor qualified. One of the two policy teachers qualified. The pair got 1/16 while four examples per policy got 14/16. |
| Can the model switch and restore? | [CPU projection experiment](gqa_cpu/README.md), [resident hybrid](hybrid/README.md) | Exact inverse on the installed FP32 buffers. The vectorized CPU projection comparison and software WebGPU runs have different clocks. No physical GPU timing is implied. |
| Does the repair affect inference? | [Full prediction check](precision/README.md) | Recovering 6,926 disabled pairs improved numerical accuracy while preserving all 281 generated IDs on eight known prompts. |
| How many weights have to be skipped? | [Physical domain](response/DOMAIN.doc.jsonl), [remainder encoding](residues/README.md), [adversarial results](stress/README.md), [range guarantee](range/BOUND.doc.jsonl), [adaptive widths](carry/README.md), [band selection](bands/MECHANISM.doc.jsonl) | All addressed BF16 expansions can move while preserving exact return under the stated coefficient, representation and stack bounds. Weight fidelity, output fidelity and task utility are separate outcomes. |
| Can a better ordering score predict a completed program? | [Changed loss](decisions/README.md) | Training order improved from 80 to 85 of 96 comparisons, but complete functions fell from three to zero of eight. |
| Can an outside classifier generate the whole answer? | [Paired codes](dispatch/README.md), [calls with arguments](slot_calls/README.md) | The classifier recovered 108/128 two-code jobs. On the second task the strongest of twelve procedures completed 38/128. |
| How much does a conventional inverse actually need? | [FP32](float_merge/README.md), [two-byte weights](narrow_merge/README.md), [conditional minimum](recovery_cost/README.md) | A compact recovery index needed only 3,427–10,250 bytes in FP16. Embedding the bits saves that index with small changes to delivered values. |
| Will ordinary subtraction restore a stack? | [Twelve numerical histories](stack_drift/README.md) | All eleven ordinary trajectories failed all six removals of the oldest program. With a prior on the original precision, the final FP32 buffer had only five wrong words. |
| Can integer addition recover a BF16 source? | [The two-byte grid](integer_bridge/README.md) | Pooling spare low bits across 32 rows worked after 12 individual rows failed. All 100 intermediate states and the final BF16 return matched. The ordinary grid with a side index incurred less error. |
| Can two-byte weights support turns and periodic lifts? | [Reversal](integer_complex/README.md), [inactive heads](inactive_heads/README.md) | Changing order changed 12,777,625 words. Ten oldest removals agreed with direct installation. Carrying the inverse in passive heads matched a 131,396-byte external index on all 96 products. The scalar writer exceeded 20 ms. |
| How fast is exact movement with the small weights included? | [100 CPU transitions](residue_cpu/README.md) | The maximum was 17.719 ms checking the destination alone and 20.968 ms checking source and destination. Registration took 17.34 s. No inference was timed. |

Only the installed model's incoming values, fixed packets and recorded runtime metadata are available to an inverse. The evaluation code often computes independent numerical reference arrays offline. Tests that verify hashes, derive expected values or evaluate counterfactuals must not be mistaken for deployment overhead or evidence of a faster deployment.

## Reading the evidence

Read the local protocol and scorer next to each result. Different workloads have different training budgets, admission rules, execution paths and evidence of retention. Development data are for diagnosis. No superiority or independent self-improvement claim follows by combining favorable measurements from different runs. See [the governing comparison](MISSION.doc.jsonl).
