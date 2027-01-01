# Self-Transform working revision

[Read the paper and appendices](working.pdf) · [Claim and scope](CLAIM.doc.jsonl) · [Number trace](claims.doc.jsonl) · [Original release](../../../docs/papers/self-transform-matched-state/README.md)

**Draft, for independent review.** One argument connects the optimizer
forks and weight programs. Give the control access to progress already
made. On handwriting that means letting the classifier and all its step
sizes keep learning. On range generation it means letting a formatter
read numbers already present in the answer. Both comparisons change which
part of the improvement we can credit to the proposed mechanism.

The main paper ends on page 21. Section 6 (pages 10–18) applies the same
question to Inkling. It separates the initial
half-precision study, integer rollback checks, regression replay, new
range cases, decision controls and a [new paired composition test](../inkling_warp_v5/README.md).
On the mixed stream, Inkling chose three of five actions correctly and
answered eight of ten requests. A text rewrite driven by the same choices
matched every response. A fixed grammar reader and formatter answered
all ten. The study establishes reversible switching on this checkpoint.
It does not establish an advantage over the strongest alternative or
learning to edit better.

### Output maps and routing

Page 14 [compares one constructed output map](../inkling_warp_v11/fold/) with the best possible rank-constrained correction. Changing the interpretation of 64 output rows achieved 4.99% error and restored every original BF16 word. Even rank 62 missed that tolerance. The calculation makes no prediction about classification accuracy.

Pages 15–16 [compare two reversible edits with trained adapters](../inkling_warp_v11/route/README.md) on the same 64 output rows. See [the interactive comparison](../inkling_warp_v11/route/readout.html) for all predictions. The [sign edit](../inkling_warp_v11/bithead/README.md) beat all eight specified low-rank controls. The external binary classifier also beat those controls. The second edit tied an external lattice classifier at 994 of 1,024. A [domain analysis](../inkling_warp_v11/domains/README.md) followed the assessment. No change to the evidence extracted by Inkling was necessary.

### A. Composition and choice

A [prospective decision fork](../inkling_warp_v6/README.md) follows on
in Appendix A (pages 22–26). Both editors retrain their choices at every shift. Only one
updates its strategy. The frozen editor and base each scored 47/48,
including 40/40 after the fork. Evolving scored 46/48. Different masks
in seven blocks yielded only one changed answer. A label-free calculation
bounded the entire fitted menu to two possible changes before scoring.

### B. Interventions inside the model

Pages 27–28 return to the [internal projection](../inkling_warp_v7/README.md).
The finite-grid inverse restored the deployed FP16 projection. Matching
movement across four families did not reveal a nonlinear advantage.
These were development cases. No independent confirmation was opened.

Pages 29–30 test [CL01](../inkling_warp_v8/README.md), which uses one
integer weight buffer. The new comparison separates translation, rotation
and a sine shear on the same projection. A perfect selector over these
fitted edits could correct only one of the six base errors. The
independent evaluation remains sealed.

Pages 31–32 isolate the [lost input coordinates](../inkling_warp_v9/README.md)
and test [checkpoint dictionaries](../inkling_warp_v9/basis/README.md).
The archived question also had a correct retrieval answer. A warmed
isolated projection met the timing limit. Its switch times exclude
model inference and reconstructing a specialist from scratch.

### C. Evidence and policy decisions

Page 33 [tests recurrent adapters](../inkling_warp_v10/README.md) and bounds how many opposite decisions one threshold can recover. The two new studies are development screens. The confirmation set remains sealed.

Page 34 [replays twelve adapter fits](../inkling_warp_v11/revisit/README.md). Continuing to 25 updates changed 44 of 64 answers and left accuracy unchanged. An [independent decomposition](../inkling_warp_v11/attribution/README.md) measures how much of the fall in fitting loss was attainable by changing a cutoff.

Page 35 [tests four narrative policies](../inkling_warp_v11/README.md).
The comparison separates the underlying facts, their combination and
the threshold used to report a decision. The model receives the rule in
English. In [reports with two subjects](../inkling_warp_v11/binding/README.md),
marking which person or object the question addressed helped a text classifier.
The same intervention left the total number of pairs Inkling solved unchanged.
Neither development panel qualified. Both independent sets remain sealed.

Page 36 [bounds every classifier of the binary factual answers](../inkling_warp_v11/ceilings/README.md). Scores retaining confidence order more pairs than that bound on order, with the same model calls. The ranking gain alone gives no increase in exact decisions.

Page 37 [trains two adapters on five eligible groups](../inkling_warp_v11/duel/README.md) and [calculates exactly what their scores can recover by monotone calibration](../inkling_warp_v11/frontier/README.md). Even an oracle combining both scores cannot match the best other decision count on two groups.

Page 38 [moves the edit to the attention query](../inkling_warp_v11/query17/README.md) and [divides the same parameter budget across both recurrent sites](../inkling_warp_v11/split17/README.md). The split fit changed which locations received attention but left the number of correctly ordered pairs unchanged. A separate local test rejects new saturation as the explanation for the initial disruption.

### D. Rank, packing and recovery

Page 39 [bounds the error of a rank-four approximation](../inkling_warp_v11/extent/README.md) to every paired conditional edit in a 448-byte family. A fixed random mask also produces large matrix errors. Neither result establishes a better decision.

Page 40 [asks how little rank can fit the winners](../inkling_warp_v11/decision_rank/README.md). We give an exact obstruction, a construction and a [separate check of finite precision](../inkling_warp_v11/finite_rank/README.md). Interpolation is easier than matching an entire score map. Neither proves generalization.

Page 41 [examines three simultaneous readouts](../inkling_warp_v11/lanes/README.md) on the same head. The test includes ordinary packing, separate files and removal of an installed program when its file is no longer available.

Page 42 [tests whether a merged adapter needs recovery bits](../inkling_warp_v11/native/README.md). A restricted starting alphabet permits an inverse with no such bits. For the same nine matrices an alternative needs just 19 to 25 bytes of recovery information. Both still need the adapter.

### E. Fitting and serving trained adapters

Page 43 [charges the same three fitted adapters for switching and inference](../inkling_warp_v11/resident/README.md) in one resident model. All 100 decisions agree. The in-place merge restores both integer projections and misses the 5% time goal under both verification policies.

Pages 44–45 compare [nine complete public adapters](../inkling_warp_v11/peft_live/README.md), [two-site substitutions in generation](../inkling_warp_v11/complex_turn/README.md) and [separate realizations of a learned rotation](../inkling_warp_v11/complex_budget/README.md). All 18 full merges unwound exactly. The base tied the unmerged models on the sixteen neutral questions. The phase codes improved matrix approximation slightly on the transfer layer. Rotating the live weights worsened it on every tested matrix.

Page 46 asks which edits preserve [the response to the actual inputs](../inkling_warp_v11/phase_response/README.md). Calibration narrowed the gap at equal packet size. The selected nonlinear turn beat four-bit rank eight on all nine releases, but the simpler calibrated control won seven comparisons against that turn.

Page 47 [calculates the required real rank](../inkling_warp_v11/response_rank/README.md) and [bounds what pure rotation misses](../inkling_warp_v11/radius/README.md). Both calculations distinguish exact real arithmetic from the deployed integer operation.

Page 48 gives the [optimal finite angle per weight pair](../inkling_warp_v11/phase_exact/README.md). Rounding helped the turn, but a small rank-eight change still won on each pooled release. [Using angle functions to encode adapter coefficients](../inkling_warp_v11/phase_path/README.md) reduced error by 0.35% against the strongest compact alternatives.

Page 49 [turns whole rows in a different plane](../inkling_warp_v11/phase_plane/README.md). This beat the earlier fixed-pair limit on all nine releases and reduced row-length changes. Adding the same direction reproduced the desired weights more closely.

Page 50 [fits the direction of nine real adapters while preserving every integer row length](../inkling_warp_v11/phase_sphere/README.md). The error exceeds the unrestricted alternative but comes within 0.216% of a lower bound under that constraint.

### F. What can the changed weights store?

Page 51 [counts the possible starts of each rounded merge](../inkling_warp_v11/native_phase/README.md). The weights can carry an inverse under a fixed histogram. A small separate index was faster. [Scoring the actual perturbation](../inkling_warp_v11/native_energy/README.md) explained most of the next improvement.

Page 52 [stores the rounding correction in the rank factors](../inkling_warp_v11/native_gauge/README.md). Keeping the adapter resident was the major cost. Reordering alone carried the entire correction.

Page 53 [recovers a whole published adapter as well as the starting words](../inkling_warp_v11/native_joint/README.md) from the active projection arrays. All four encoders did this. A stronger binary code disturbed the weights less than quarter turns.

Page 54 [retains three public adapters in the deployed weights](../inkling_warp_v11/native_library/README.md), including the inactive ones. [Coding factor fields](../inkling_warp_v11/factor_entropy/README.md) removes the apparent capacity barrier for a parity competitor.

Page 55 [compares one-byte block codes](../inkling_warp_v11/phase_rate/README.md) under the same movement restriction, then lets the binary alternative [move both coordinates](../inkling_warp_v11/phase_bank/RELAX_RESULT.doc.jsonl). That single change reverses the ranking.

Page 56 gives a [lower bound for every parity decoder](../inkling_warp_v11/phase_nonlinear/PROOF.doc.jsonl), including nonlinear ones. On one common distribution the phase construction strictly beats that bound. It can use more moves at an individual starting position.

Page 57 gives the [seven-code comparison](../inkling_warp_v11/phase_bank/README.md) on the actual three-adapter library. The best binary alternative changes fewer words if both axes may move.

Page 58 [solves the four-word problem](../inkling_warp_v11/phase_four/README.md) at the largest possible fixed rate. It also gives the opponent a [different decoder at each starting point](../inkling_warp_v11/phase_prices/README.md).

Page 59 proves a [response optimum for reversible quarter turns](../inkling_warp_v11/phase_shell/PROOF.doc.jsonl). Implementations on 64 Inkling rows miss both hundredfold targets.

Page 60 [tests all 14 groups](../inkling_warp_v11/phase_groups/README.md) and [all 15 nonempty adapter combinations](../inkling_warp_v11/phase_many/README.md). The library fits but one state misses the predeclared movement target.

### G. A local advantage over a trained adapter

Pages 61–62 give the [comparison with five trained adapters](../inkling_warp_v11/head_to_head/primary/TABLES.doc.jsonl) and the [audit of every cutoff](../inkling_warp_v11/phase_margin/README.md). The 448-byte rotation improves order on one-person amendments. Its only win over a fitted adapter at the same site comes on two-person amendments, where a single shift can explain every edited choice.

### H. What does an exact recovery preserve?

Pages 63–64 separate the [retry test](../inkling_warp_v11/loop_decision/README.md) from the [full-model recovery check](../inkling_warp_v11/native_live/README.md). The published AntiLoop adapter missed the immediate-action gate. Two numerical encoders reproduced those first decisions and restored the adapter and starting weights. Neither earned credit for a useful behavior.

Pages 65–66 cover [combined adapter recovery](../inkling_warp_v11/phase_fleet/README.md), a [limit on movement](../inkling_warp_v11/phase_fit/README.md) and two generated restrictions on the decoder.

Pages 67–68 test [training the output rows](../inkling_warp_v11/phase_head/README.md) and [transfer to 215 new users](../inkling_warp_v11/phase_transfer/README.md). The chosen readout got 707/896, versus 585 for the strongest in-budget LoRA and 712 for a separate classifier. Two native controls got 709.

Page 69 separates [choosing coordinates before rounding](../inkling_warp_v11/phase_pivot/README.md) from [coupling directions across two tasks](../inkling_warp_v11/phase_pencil/README.md). Exact fits of the small transformations coexist with a loss in the larger projection.

### I. Which changes alter the answer?

Pages 70–71 compare [three complete attention adapters](../inkling_warp_v12/teachers/README.md) and [the next turn with AntiLoop](../inkling_warp_v12/turns/README.md). The latter fixed the progress timeout and introduced a new timeout on a stalled case.

Pages 72–73 derive [a reversible map on the original FP32 buffers](../inkling_warp_v12/lifts/README.md) and separate [the real weight coverage](../inkling_warp_v12/response/COVERAGE.doc.jsonl) from [generated CPU timing](../inkling_warp_v12/packed_cpu/README.md) and [software Vulkan replay](../inkling_warp_v12/doppler/README.md).

### J. Generating programs with a reversible edit

Page 18 and pages 74–75 ask how much rank was needed for the [generated functions](../inkling_warp_v12/generation/README.md). A high-rank change and a rank-one adapter produced the same 281 tokens. The [finite bound](../inkling_warp_v12/span/README.md) and [learned grouping](../inkling_warp_v12/cells/README.md) address reconstruction of weights, a separate objective.

Page 76 distinguishes the [optimized array clock](../inkling_warp_v12/gqa_cpu/README.md) from serving inside one full model, including a [hybrid Doppler deployment](../inkling_warp_v12/hybrid/README.md). The CPU switch test cleared its primary criterion and missed the stricter one. The deployment uses software Vulkan.

Pages 77–78 follow a [single punctuation decision](../inkling_warp_v12/punctuation/README.md) back to the fitted operations. The [interactive pair](../inkling_warp_v12/example/README.md) shows one instruction in both directions. The [coverage result](../inkling_warp_v12/residues/README.md) measures how a change of representation reduces the error when applying either a fitted turn or a LoRA.

Pages 79–81 give the [collision](../inkling_warp_v12/stress/README.md), [three-change bound](../inkling_warp_v12/range/BOUND.doc.jsonl) and [alternative representations](../inkling_warp_v12/carry/README.md), followed by the [492-byte experiment](../inkling_warp_v12/micro/README.md). Decreasing the error in the weights and recovering a sequence of decisions are different tests.

Page 82 checks [what reaches the logits](../inkling_warp_v12/precision/README.md). Recovering small weights improved numerical fidelity but left every generated ID unchanged. A separate [100-switch test on real CPU matrices](../inkling_warp_v12/residue_cpu/README.md) measured the price of checking both ends of the transition.

### K. Which decisions require a specialist?

Page 83 compares [two policy fits](../inkling_warp_v12/workflows/README.md) with a predictor that can see only the preceding answer tokens. A [changed objective](../inkling_warp_v12/decisions/README.md) improved training pair order while losing whole programs. Page 84 gives an outside classifier its own generator on [two-code jobs](../inkling_warp_v12/dispatch/README.md) and [typed calls](../inkling_warp_v12/slot_calls/README.md).

Page 85 compares [six LoRA ranks](../inkling_warp_v12/slot_calls/RANKS.doc.jsonl) and [paired errors](../inkling_warp_v12/call_parts/TABLES.doc.jsonl). Rank 32 gained nine complete calls over rank four against a required twenty. Both lost the same factual answer. No compact fit followed.

Page 86 checks whether [punctuation and stopping](../inkling_warp_v12/call_gradients/TABLES.doc.jsonl) explain the gradient concentration. They contributed 11.6% of the leading signed projection at the base. The [24-layer measurement](../inkling_warp_v12/call_sites/TABLES.doc.jsonl) distinguishes the local gradient from the rank needed for correct generation.

### L. What does exact restoration cost?

Pages 87–88 give the [inverse cost](../inkling_warp_v12/recovery_cost/README.md) conditional on the exact ordinary outputs and independent BF16 inputs. The [two-byte implementation](../inkling_warp_v12/narrow_merge/README.md) restored the original BF16 words after FP16 delivery. The separate index requires only 3,427–10,250 bytes in these states. This comparator matters more for memory attribution than a full backup.

Page 89 covers [accumulated drift](../inkling_warp_v12/stack_drift/README.md) on the same 100 changes. Counting differences after projection to the original precision sharply reduces the remaining error.

Page 90 asks when [a two-byte integer grid](../inkling_warp_v12/integer_bridge/README.md) can give back the original BF16 source. Every intermediate image was checked. The original BF16 return is a separate operation after the ten integer returns.

Page 91 tests [turns and periodic shears](../inkling_warp_v12/integer_complex/README.md) at two bytes per word. Using a spare bit in the [untouched heads](../inkling_warp_v12/inactive_heads/README.md) preserves the same effective weights as a separate 131,396-byte index. Both readers agree on 96 products. The three packets address the same task.

Page 92 places [the same two-byte edit inside one resident model](../inkling_warp_v12/phase_service/TABLES.doc.jsonl). All 100 verified changes finished in under 20 ms after registration. The eight development functions, factual probes and exact BF16 return all passed. The tie with unmerged LoRA remained. The [isolated matrix tests](../inkling_warp_v12/inactive_heads/CPU.doc.jsonl) report separate costs for storing recovery data.

Page 93 times [32 batches in varying order](../inkling_warp_v12/head_service/TABLES.doc.jsonl). The embedded method missed the 5% target against the index and both LoRA implementations. The three projection readers and every operation outside generation together occupied [less than 0.74% of either decision window](../inkling_warp_v12/head_service/SCOPE.doc.jsonl). The [first auditor failed](../inkling_warp_v12/head_service/CORRECTION.doc.jsonl) because it used the score digest of the earlier rank reader. The recount checks the admitted two-byte reference without a tolerance.

### M. Which changes carry the specialist's behavior?

On 16 Hemlock development requests a 15,944-byte shared rank-one edit solved 15 after [fitting complete answers](../inkling_warp_v14/DIRECT.doc.jsonl). Sine and linear lifts each solved one. Four examples solved all 16. The reserve stayed closed.

Page 94 removes all 72 query, key and value updates from a [public Hemlock specialist](../inkling_warp_v14/README.md). It kept the same 15 successes. Those updates alone solved none. Pages 95–96 measure the fitted responses and [change the partner weights](../inkling_warp_v14/STABILITY.doc.jsonl). Page 97 compares direct fits and separates the stored instruction from the additional 580,386,816 resident bytes on 96 matrices.

Page 98 checks [32 earlier calls](../inkling_warp_v14/VOCABULARY.doc.jsonl) under four versions of the prompt. With a vocabulary of intent and argument names the unedited model solved nine, ahead of the saved rank-four and rank-32 fits at six and five. Removing the layer-23 value update recovered only one of the rank-32 adapter's two factual losses and introduced a different error.

[Research assignment for the next experiment](RESEARCH_PROMPT.doc.jsonl)

## Build and verify

From this folder in a full checkout, run `bash verify.sh` with Python 3.11+,
NumPy, a C11 compiler, Node 22, Poppler and Tectonic with its TeX resources already cached.
It checks both frozen v1 files, the v3 through v12 records, the v14 comparison, counterfactual
corruption tests, paired results, generated numbers, page count, references
and rendered text. For the original comparator replay, see
[verify-reference.sh](../inkling_warp_v3/verify-reference.sh). Remeasuring
GPU timing requires the pinned hardware runtime.

The first v8 verification list included 14 local CPython caches and three
ignored logs. We included the original logs. The verifier now checks the
87 portable files and recombines their hashes with the 14 [cache hashes](../inkling_warp_v8/CACHE.sha256)
to reproduce the original 101-entry list byte for byte. Verification needs
no local caches or sealed prompts. The four [v11 numerical records](../inkling_warp_v11/phase_pencil/results)
also travel with the source. An earlier checkout could read them only
from the original working directory. Regrading these records reproduced
the published counts for all 108 matrix pairs.

[source.py](source.py) lists the article sections and the appendices in order.
Each TeX source fills its counts from checked inputs. For example, [language_numbers.py](language_numbers.py)
reads the function and deployment results for Section 6.9 and Appendix J.
The build takes the unchanged optimizer sections and figures
from the frozen archive. The rendered source and PDF go into build/.
No release files are replaced. Do not upload this working copy. The source
archive and preview in the release slot remain the v1 snapshot.

## Review status

| Check | Status |
| --- | --- |
| Pinned release and checked endpoint medians | Verified by source.py |
| Reproducible comparisons and limits | [New code and receipts](../inkling_warp_v4/README.md) |
| Independent blind range author and scorer | [Frozen inputs and rule](../inkling_warp_v4/SEAL.doc.jsonl) |
| Internal projection | [Independent development recount](../inkling_warp_v7/independent.json) and [context replay](../inkling_warp_v7/CACHE.doc.jsonl) |
| Independent manuscript review | Open |
| Matched end-to-end economics | Open. The adapter had different preparation and supervision. |
| Written policy to edit | [Compiler and constrained controller](../inkling_warp_v5/DISPATCH.doc.jsonl) |
| Matched strategy evolution | [Inkling decision fork](../inkling_warp_v6/README.md) with both arms refitting and a frozen comparison policy |
| Transfer from a specialist | [Teacher removal and prompt comparisons](../inkling_warp_v14/DECISION.doc.jsonl). Development only. |
| Author sign-off and submission | Open |
