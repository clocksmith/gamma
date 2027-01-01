# ST14 | A shared weight program on Inkling 2 Mini

**After fitting complete answers, a 15,944-byte shared rank-one edit solved 15 of 16 Hemlock requests. The sine and linear lifts each solved one. Four examples solved all 16.** The additive baseline led the compact edits. No method could beat prompting on development accuracy. Under the [frozen comparison](PLAN.doc.jsonl), the independent reserve stays closed and ST14 remains at Rung 2.

[Decision](DECISION.doc.jsonl) · [Reconstructed tables and paired results](TABLES.doc.jsonl) · [Saved packets](task_packets/) · [Reproduction](REPLAY.doc.jsonl)

## Fitting answers on one resident model

| Development method | Native functions /16 | Including translation /16 | Kept /15 |
|---|---:|---:|---:|
| Base | 0 | 9 | 15 |
| Four examples | 16 | 16 | Same weights |
| Full public specialist | 15 | 15 | 15 |
| Rank one, eight bits | 15 | 15 | 15 |
| Sine lifts | 1 | 3 | 15 |
| Clipped linear lifts | 1 | 3 | 15 |
| Rank four, two bits | 0 | 10 | 15 |
| VeRA | 0 | 1 | 15 |

The [five direct fits](DIRECT.doc.jsonl) started from the activation fits below, enabled all 24 routers and used 16 training functions. Four validation functions selected between steps 8 and 16. All five selected step 16. Rank refers to the additive factors before grid rounding and skipped pairs. All five kept the 15 factual answers the base model got right. After removal the [run log](receipts/direct.jsonl) records the original whole-model and probe hashes.

The [rank-one edit](receipts/direct_rank1.score.json) and the [public specialist](receipts/teacher.score.json) passed 14 requests in common. The edit solved `studio` but failed `star` with only 22 of 324 inputs correct. The specialist did the reverse. The edit kept all nine solutions from base plus translation and added six. The two lifts passed the same cases despite eight differences in generated text. Their one native success, `levels`, was already recoverable with translation.

The compact fits used both specialist responses and labelled examples. Equal totals do not establish equivalent specialists, a compression ratio at equal quality, or autonomous editing. Enabling routers and changing the loss together prevents attributing the gain to either alone.

## Replaying the saved edits

After [two setup failures](REPLAY.doc.jsonl#initial-attempts), a [fresh process](receipts/replay.jsonl) rebuilt on the original host reproduced all 48 predictions byte for byte. The unedited model generated 624 tokens, the sine lifts 751 and rank one 666. All six batches matched their original first logits and token sequences. The separate scorer reproduced all three score files. After each removal, the FP32 and BF16 site hashes, full model hash and original factual logits matched. The replay used the same 16 development requests without the teacher or Hemlock training examples. It checks reproducibility on the same machine.

## Fitting the specialist's internal responses first

The [frozen comparison](PLAN.doc.jsonl) uses a real Hemlock specialist. Its [reference log](receipts/reference.jsonl) records all 144 attention products, the expert and vocabulary updates, and captured query, key and value responses for 16 fitting and four validation requests. The full teacher has no expert-router update. A total of 72 selected matrices have targets. The same matrix may be called three times on a token. The 24 layers execute 48 times in total.

Each [packet](packets/) takes 14,464 bytes for four shared coefficient pairs, 1,440 bytes for 96 local instructions and 40 bytes for framing and checksum. The router portion reserves 2,792 of those bytes and has zero gain in the activation fit. Initialization, controls and selection are in [the protocol](MECHANISM.doc.jsonl). The first comparison uses one seed. No skill selection happens inside Inkling.

| Development method | Native functions /16 | Including translation /16 | Kept /15 |
|---|---:|---:|---:|
| Base | 0 | 9 | 15 |
| Four examples | 16 | 16 | Same weights |
| Complete public teacher | 15 | 15 | 15 |
| Teacher with only Q/K/V | 0 | 6 | 15 |
| Teacher without Q/K/V | 15 | 15 | 15 |
| Teacher with all attention updates alone | 0 | 0 | 15 |
| Shared wave | 0 | 8 | 15 |
| Shared clipped linear shear | 0 | 9 | 15 |
| Shared rank one | 0 | 8 | 15 |
| Shared two-bit rank four | 0 | 9 | 15 |
| VeRA | 0 | 9 | 15 |
| Shared input columns only | 0 | 10 | 15 |
| Raw rows with 32 fixed input columns | 0 | 9 | 15 |
| Same fixed columns with rows sorted by norm | 0 | 9 | 15 |

The [full generation log](receipts/contest.jsonl) links each packet to its score and checks the original 96 matrices and baseline logits after removal. The final whole-model digest matches. The [independent scorer](score.py) requires termination and agreement on all 324 input pairs. The translation column tries the existing restricted translator on syntax failures. A second interpreter rechecks all [parsable trees](receipts/trees.json) with `python3 -B trees.py`. This does not repeat parsing from private strings.

## What the specialist contributes

In the [follow-up](COVERAGE.doc.jsonl), [removing the query, key and value updates](receipts/rest.score.json) preserved every pass and failure. Only the text of the passing `star` response changed. With [those updates alone](receipts/qkv.score.json) the specialist produced no native function that parsed. Keeping [all 144 attention updates](receipts/attention.score.json) still yielded zero. The experts and vocabulary head were present together in both successful configurations. These tests do not distinguish their contributions or rule out other ways to train the attention weights.

The [mask log](receipts/coverage.jsonl) records full-strength factors with zeroed contributions. The all-zero mask restored base factual logits. Restoring all factors recovered the complete specialist's factual digest after each mask. Detaching the specialist restored the original model and factual digests. Mask sizes count active contributions only. The full specialist remained loaded.

## A different failure on the ST13-C calls

We replayed the [original 32 MASSIVE requests](VOCABULARY.doc.jsonl) using the unedited checkpoint and both saved LoRA fits. Their original prompts reproduced all 96 token streams. All 384 grades agreed with the original exact-string scorer. The two lists contain only the 16 intent names and 19 argument names seen in training. The latter list covers all required names on 31 requests.

| Complete calls /32 | No list | Intents | Arguments | Both |
|---|---:|---:|---:|---:|
| Base | 0 | 0 | 0 | 9 |
| Rank four, two bits | 0 | 1 | 0 | 6 |
| Rank 32, FP32 | 0 | 1 | 1 | 5 |

Intent names alone gave base 31 correct intents. Argument names alone gave it ten exact argument sequences. Neither solved a complete call. Across all 12 combinations, [19 requests failed every time](receipts/calls.json). More information and extra prompt tokens helped with part of the task. The original zero cannot identify a matrix rank requirement.

The [ten single-site interventions](receipts/vocabulary.jsonl) also narrow an attribution in the [ST13-C verdict](../inkling_warp_v13/st13c/ST13C_STAGE1_VERDICT.doc.jsonl). The layer-23 value update alone lost factual answer 11. Omitting it from the five-site fit recovered 06, lost 00 and still missed 11. No individual site lost 06 alone. These results do not show that the large norm of one update caused both failures. The replay used a 38,928,384-byte copy of the five original matrices and recovered the initial model and probe hashes.

## How much came from the original pairing?

Across [five paired starts](receipts/stability.jsonl), the wave reduced normalized response error by **4.68%** on average. Matched Gaussian partners achieved 4.67%, shuffling entries achieved 4.62%, the clipped linear shear reached 4.72% and VeRA reached 5.28%. VeRA beat wave on all five starts. The four validation requests also selected checkpoints. These repeats do not supply new test examples or prove equivalence with random features.

On the first installed wave, giving every measured response its best possible scalar after seeing the validation target would raise the reduction from 4.72% to only 4.92%. This calculation projects the teacher change onto the measured response at each site. It cannot predict a different learned direction.

## Geometry and cost

On the [teacher response comparison](receipts/fits.jsonl), wave reduced mean normalized squared error by 4.72% relative to no edit. An entrywise shuffle achieved 4.56% and VeRA achieved 5.24%. This does not establish an advantage from using the original pairing. The fitted wave gave 24 distinct response hashes in each family on a common probe. Zero coefficients alone limited rank to at most 2,270 for queries, 1,012 for keys and 1,017 for values. The best four singular directions of the measured probe responses accounted for 13.27% of their energy on average. Neither diversity nor spread proved useful transfer.

[Separate switching measurements](receipts/switches.jsonl) used generated packets with all 96 sites active, including the routers. The C implementation checks the whole bundle before writing. Neither the nonfinite input nor the range failure at site 95 changed the supplied buffer. Across 100 measured transitions, each repeated stack matched its first hash. Ten removals of A under B and C reproduced a direct BC installation. The ten stack states had different hashes. Reversal restored the original FP32 and BF16 word digests. This establishes repeatability and recovery under exclusive access. It does not give crash recovery or an independent calculation of every intermediate state.

The 290,193,408 words cost 580,386,816 bytes as BF16 and 1,160,773,632 bytes in active FP32. No backup supplied recovery. The FP32 expansion costs as much space as a BF16 copy. In one wave application 117,654 of 145,096,704 pairs lay outside the supported grid and were left alone. Across tested switches the median was 927.85 ms before hashing and 1,405.81 ms with readback. The worst verified change took 4,561.17 ms, far beyond 20 ms. VeRA separately used 2,662,440,960 bytes in expanded bases and vectors in this implementation. [Earlier two-byte work](../inkling_warp_v12/integer_bridge/README.md) stored signed integers while active and restored BF16 at exit on three other sites.

[Original synthetic comparison](SCREEN.doc.jsonl) · [teacher coverage check](COVERAGE.doc.jsonl) · [paired repeat protocol](STABILITY.doc.jsonl) · [direct task fit](DIRECT.doc.jsonl) · [vocabulary intervention](VOCABULARY.doc.jsonl)
