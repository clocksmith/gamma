# ST15 | What actually changes when Inkling specializes?

**On a physical Doppler GPU, Inkling generated 96 replies without fetching another expert after the first answer token.** [Half the experts per layer](PARTITION-RESULT.doc.jsonl) stayed on the device. Both compact edits and cached examples got 16/16. The scheduled edit saved [1.50% over examples](PARTITION-PAIRS.doc.jsonl), below the five percent goal. Even perfect per-request choices could save only [1.42%](HORIZON-TABLE.doc.jsonl) over the fastest fixed method. On [longer factual replies](TRIPLES-RESULT.doc.jsonl), that expert restriction lost 5 to 9 previously correct answers out of 48, depending on the program. Keep the full expert bank available by default. Self-Transform remains at **Rung 2**.

[Current Rung 3 scorecard](RUNG.doc.jsonl) · [Ten research decisions and the promotion criteria](ROADMAP.doc.jsonl) · [Recount the evidence](#recount-without-a-device)

[Learning one correction per check](signals/RESULT.doc.jsonl) fixed six of the original review mistakes and introduced one. It got 57/64, against 56 for a simpler correction.

[Checking answers while reading](verified/RESULT.doc.jsonl) preserved all 52 correct drafts from the cached role. It took 499.77 s against 513.72 s for the best rival. The 2.72% saving missed the target.

[Independent questions](branches/RESULT.doc.jsonl) shared one reading with exact agreement on 337 comparisons. They took 18.59% less time than four separate requests and answered all four questions correctly on only 17/64 drafts.

On [64 draft replies](preview/RESULT.doc.jsonl), four independent files read one model state trajectory and made all four correct judgments on 45 drafts. Eight cached examples got 52. The files caught one disclosure the prompt missed and raised four false alarms. [Recount all 19 methods](preview/README.md).

[Two 12,740-byte skills](switch/RESULT.doc.jsonl) ran on separate visits in one local Reploid session. Removing either reproduced the other’s original answer and logit hash. Both active solved only 2/8 request pairs, against 7/8 with four cached examples. Ordinary code for search plus cached examples for writing solved 8/8 on replay. [Open the replay](switch/KIT.doc.jsonl).

On [64 conversational requests under two CI policies](language/RESULT.doc.jsonl), ordinary code solved 113 of 128 plans. The full prompt got 106 and compressed rules with retrieval got 91. Fixing the code closed the gap on the original requests. The revised planner missed [seven of 32 fresh ones](language/followup/RESULT.doc.jsonl). Only a simulation is available.

A [15,967-byte program](BY-DOMAIN-RESULT.doc.jsonl) chose the edit for inbox and travel and examples elsewhere. It solved **76/128** on replay. The best unedited combination in hindsight tied it. The estimated CPU time difference at that score was 4.23%, below 5% before including setup and switching. An ordinary unmerged adapter can use the same program.

The [query and output program](STAGES-RESULT.doc.jsonl) got 65/128. It solved 11 calls the domain rule missed and lost 22. Even choosing the right response from either on each request would give 87. The ten-point lead over 76 needs 89.

On 128 assistant requests, [constrained retrieval](USUAL-RESULT.doc.jsonl) completed **68 calls**. The same grammar with a 12,360-byte attention program completed 63. Both [improved](USUAL-TABLE.doc.jsonl) over unrestricted generation. A [dictionary of earlier phrases](LOOKUP-RESULT.doc.jsonl) raised retrieval to **74** and the edit to 70 on replay. The [best of four terminal corrections](TERMINAL-RESULT.doc.jsonl) got 43. Even [perfect copying](OUTLINES-RESULT.doc.jsonl) after all earlier choices are fixed tops out at 80 for retrieval. With retrieval's current actions and the available labels, [even perfect extraction](USUAL-PATHS.doc.jsonl) would give 115. Reaching 90 percent requires 116.

On [36 Reploid search requests](CHAT-RESULT.doc.jsonl), four examples solved 33 under a changed tool contract and a late edit solved 26. A [retrospective application replay](LITERAL-RESULT.doc.jsonl) checked for a missing term first and used a single interpretation across versions. Four examples then covered all 36 old, new and restored cases with no extra reads. The same rules with the late edit covered 31. The [standalone parser](SCOPE-TRANSFER-RESULT.doc.jsonl) read outside scope once. Keep it out of production.

## Decisions for Reploid

* **Keep all three visits.** Changing the schedule of an attention edit [gained one function](VISITS-RESULT.doc.jsonl). Removing a visit [lost thirteen](EXIT-RESULT.doc.jsonl). Timing the correction and removing a block of model computation have different effects.
* **Give every method the same option to reduce expert traffic.** Keeping all 48 visits and using [six outer experts during generation](NARROW-RESULT.doc.jsonl) reduced measured uploads by 20.49–20.91% with all 16 functions still correct. Five answers across the three methods changed text. The controls tested only the first factual score vector. A model making this trade needs a distinct identity in Reploid.
* **Test a change at the point it takes effect.** [Half the experts per layer](RESIDENT-RESULT.doc.jsonl) kept 16/16 on CPU after reading the prompt at full width. Applying the same restriction throughout lost two original facts. The [attention specialist](ONSET-RESULT.doc.jsonl) needed an earlier start. Activating it at the last prompt token got 3/16. Providing the function declaration without any edit got 14/16. [Starting after the declaration](REPLY-RESULT.doc.jsonl) raised it to 16/16 with the attention program.
* **Keep the ordinary sidecar as a rival.** It costs [0.635% of block time](TWIN-RESULT.doc.jsonl) on the paired GPU trace. The [checked provider](CONTEXT.doc.jsonl) accepts one active adapter. Batching sixteen corrections cannot establish a saving for this use.
* **Check active retention separately from undo.** A [3,160-byte intervention](BLEND-RESULT.doc.jsonl) changed which experts ran and their relative contributions. Its three [training orders](ORDERS-RESULT.doc.jsonl) solved 15, 15 and 14 functions. One lost a fact while active. All restored exactly. A [terminal readout](TAPE-RESULT.doc.jsonl) allowed scores to be rebound with the same history. [Regrouping](REPEAT-RESULT.doc.jsonl) led to a lost fact on its third fit. The [selection screen](ELIGIBILITY.doc.jsonl) still lacks a second reliable placement.
* **Measure whole outputs.** Across [six assistant domains](CATALOG-RESULT.doc.jsonl), prompting with retrieved examples picked the right action on 118 of 128 requests and filled in 59 completely. Even [perfectly renaming and reordering](ARGUMENTS-TABLE.doc.jsonl) the best of three responses per request would leave 35 errors. The [joint span readout](RANGES-RESULT.doc.jsonl) made 60 complete calls, the [compact readout](TAPS-RESULT.doc.jsonl) made 57. Both this panel and Hemlock are development data.

## Results from one resident checkpoint

| Question | Finding | Evidence |
|---|---|---|
| Which parts of the trained edit suffice? | Q/K/V alone preserved all 15 successes. The public specialist preserved its own 15 successes with those parts removed. | [Masks and CPU timing](HEMLOCK.doc.jsonl) |
| Do the resulting changes in expert choices carry the coding gains? | Expert membership changed at 63.82% of positions. Forcing both original choices and their weights preserved all 15 correct functions and lost one factual answer. | [Paired intervention](PATH-RESULT.doc.jsonl) |
| Could merging the rank-one sidecar save 5%? | The correction took about 0.55% of CPU time inside the measured operations. On staged physical WebGPU its paired overhead was 0.635% of GPU block time. Whole-request savings remain unmeasured. | [Inconclusive first run](GPU-RESULT.doc.jsonl) · [Same-submission comparison](TWIN-RESULT.doc.jsonl) |
| Can small bias changes be combined independently? | Of 3,051 individually safe moves, 1,365 **pairs** conflicted. A compatible selection of 2,167 moves preserved all 15,216 protected ordered expert lists. It changed many other lists and did not reduce measured load imbalance. | [Proof](ROUTES.doc.jsonl) · [Live replay](ROUTE-RESULT.doc.jsonl) |
| Can adjacent weights supply a dictionary? | A seven-direction basis captured 0.012576% of one successful attention edit's squared movement. | [Quadrant experiment](QUADRANT-RESULT.doc.jsonl) |
| Can a different order of reading improve sentence tagging? | Reversing the middle pass solved five of 80 complete sentences. Shuffling solved six. | [Reading experiment](WORD-RESULT.doc.jsonl) |
| Can the earlier two states replace the third word state? | Even choosing mixtures with knowledge of the answer, the frozen head can score at most 644/959 within its norm bound or 722 at any magnitude. The third pass scored 748. | [Exclusions](SPAN-RESULT.doc.jsonl) · [Exact ceilings](CELLS-RESULT.doc.jsonl) |
| Do alternating anchors explain the edit or its training gradient? | They capture 0.011874% and 0.039714% of squared energy respectively. Retire this basis. | [Pre-grade ranking and evidence](RANK-RESULT.doc.jsonl) |
| When should the shared correction act? | First and third visits at √(3/2) strength gave 16/16 with all 15 facts. The graph still ran all 48 blocks. | [Arm V](VISITS-RESULT.doc.jsonl) |
| Can Inkling simply drop its last recurrent visit? | Two visits solved 2/16. Both shorter graphs always answered YES on factual probes. Skip the refit. | [Independent exit comparison](EXIT-RESULT.doc.jsonl) |
| Can a tiny predictor replace the missing pass? | At best 4/16. Three predictors removed over 40% of state error and produced zero parsable programs. | [Forced prefixes and free decoding](SHORTCUT-RESULT.doc.jsonl) |
| Do examples rescue the short graph? | Four examples fell from 16 to 2. They solved a different pair from the saved specialist. | [Two-pass controls](DEPTH-RESULT.doc.jsonl) · [Declaration check](HEADERS-RESULT.doc.jsonl) |
| Do opposite changes cancel across core visits? | Factual logits moved 1.45× and 1.42× as far as isolated changes. Stop before training. | [Finite perturbations](PULSE-RESULT.doc.jsonl) |
| Is there a bigger saving at 16 simultaneous corrections? | On the fixed GPU trace the median extra time was 10.315% separately and 3.379% packed. Five of six controls were quiet. The gate stays unresolved. Reploid admits one adapter. | [Scaling study](SCALE-RESULT.doc.jsonl) · [Reploid contexts](CONTEXT.doc.jsonl) |
| Can we find a smaller subset of the learned edit? | The ranking reached 0.8804. Values alone handled 15 functions and kept all 15 facts with one correction per block. | [Six masks](BREADTH-A-RESULT.doc.jsonl) |
| How much can routing change while retaining the factual paths? | At least 52.843% of coding decisions could change individually. One packet preserved all 15,216 protected selections and every logit bit. | [Certified freedom](FLEX-RESULT.doc.jsonl) |
| Does a constant gain explain the timing result? | Fixed peak, mean and original gains scored 13, 15 and 15. The repeated schedule scored 16 and kept the same 15 facts. | [Constant controls](AMPLITUDE-RESULT.doc.jsonl) |
| Is single-intent routing a useful fresh quality contest? | A text index solved 435 of 448 public development requests across 28 other intents. Just 2.90 points remain. | [Ordinary rival](INTENTS-RESULT.doc.jsonl) |
| Can we combine a smaller packet with the winning schedule? | 3,440 bytes reproduced the value mask exactly. Timing lifted full attention from 15 to 16 but cut values alone from 15 to 9. | [Export and interaction](VALUE-RESULT.doc.jsonl) |
| Can two disjoint families learn the task? | The three attention fits scored 16, 16 and 14. Router projections scored zero, recurrent K/V three, and expert outputs 5/16. Stop this selector. | [Disjoint fits](BREADTH-RESULT.doc.jsonl) · [Agreement](SEEDS-TABLE.doc.jsonl) |
| Can all 48 blocks run together on the shared GPU? | One loaded Doppler pipeline matched every recorded full logit hash in four conditions at both 2 and 32 positions. The outer experts use a host bank. | [Physical GPU](PAGED-RESULT.doc.jsonl) |
| Can a selection table carry a language? | Three independent selection fits scored zero. A pre-sigmoid change that can affect mixture strength solved 11/16. All kept 15 facts. | [Offset comparison](ROUTER-RESULT.doc.jsonl) |
| Can a new classifier overcome the old word ceiling? | Centering raised two visits from 803 to 960/1,182. The stronger three-visit reader scored 1,007. | [Word conditioning](CARRIER-RESULT.doc.jsonl) |
| Can both specialists generate independently on a physical peer? | Both passed 16/16 with 15/15 facts on one Doppler GPU. Four examples also passed 16/16. One CPU text changed on GPU without a functional loss. | [GPU transfer](DEVICE-RESULT.doc.jsonl) |
| What predicts external expert traffic? | Earlier requests cut simulated bytes by 8.68% and 8.88% against local controls. The proposed clock and forecast failed. | [Traffic](TRAFFIC-RESULT.doc.jsonl) |
| Can partial verification exactly replace replay? | Keeping one of two or three changed retained scores and cache bytes. Two of three matched. All greedy choices and one cancellation check passed. | [GPU history test](CUT-RESULT.doc.jsonl) |
| Is the cache benefit specific to one compact program? | The other program's counts already save 5.59% and 6.24% on the same slot layout. Close the proposed mixture. | [Profile transfer](PROFILE-RESULT.doc.jsonl) |
| Can text alone identify a tool and fill every field? | In six supplied domains, the best new text classifier recovered 100/128 actions and 36 complete calls. | [Typed assistant requests](DESKS-RESULT.doc.jsonl) |
| Can the expert score table alone carry the skill? | The calibrated 3,160 B program reached 15/16 and kept 15 facts. At unit gain, each effect alone gave zero and both together gave 11. | [Selection and mixture](BLEND-RESULT.doc.jsonl) |
| How much does the unchanged model help an outside classifier? | Prompt and word states lifted exact calls from 36 to 48/128. Only 85 requests even have a full field pattern seen within their domain. | [Cross-domain extractor](FIELDS-RESULT.doc.jsonl) |
| Did the 3,160 B recipe replicate? | It scored 15, 15 and 14 functions. The second order lost one fact while active, failing the robustness requirement. | [Order dependence](ORDERS-RESULT.doc.jsonl) |
| Does the most stable part of the expert program suffice? | Both visits together solved 15. Either alone solved zero even at matched strength. This tests two parts trained together. | [Timing and order](HALF-RESULT.doc.jsonl) |
| Can one loop learn the expert edit alone? | Fitted separately, loop 2 solved 2/16 and loop 3 solved 1/16. One training order, and half as many trainable offsets as the joint edit. | [Single-loop fits](ONE-LOOP-RESULT.doc.jsonl) |
| Does splitting a half-size expert edit over both loops help? | It solved 2/16, or 3/16 at matched strength. The cause stays open: a compressed edit with 720 offsets, acting on every layer in both loops, had reached 12 to 15. Stop. | [Split fit](SPLIT-LOOP-RESULT.doc.jsonl) |
| Do the examples themselves need more than 512 bytes? | The four examples fit in 495 B with a checksum. They still add 430 tokens per request. Every GPU input digest matched. | [Ordinary compression](DEMO-RESULT.doc.jsonl) |
| Can both interventions fit under 512 bytes? | A 496 B specialist kept 15 facts in every run but scored 12, 14 and 15. The spread exceeded the limit by one. | [Sparse encodings](BITS-RESULT.doc.jsonl) |
| Can a small readout skip generating a tool call? | Reading frozen states gave 45/128 in 9,040 B per domain or less, and 51 with dense coefficients. The compact predictor missed the required control margins. | [Complete calls](ANSWER-RESULT.doc.jsonl) |
| Can one shared direction reproduce correctly paired examples? | 8.25% oracle. Layer signs 43.50%, mixed signs 44.85%. Close both proposed mechanisms. | [Response test](SIGNALS-RESULT.doc.jsonl) |
| Does a written predicate survive the tail? | 0.7520 detector AUROC. Only 119/256 signs survive at the fixed reader. | [Signal test](SIGNALS-RESULT.doc.jsonl) |
| Could repeated tokens avoid enough expert uploads? | Best bounded reuse saved 8.89% and 8.75% in simulation. Ordinary width six saved over 15%. | [Traffic test](MEMO-RESULT.doc.jsonl) |
| Can a compact list of frequent experts improve the transfer budget? | Under 4% savings after matching retained rank. Stop the rule. | [Fixed profile](ALLOWANCE-RESULT.doc.jsonl) |
| Are these six domains already solved? | Retrieved examples gave 118 right actions and 59 complete calls. No fixed pair cleared 80% on any domain. | [Catalog](CATALOG-RESULT.doc.jsonl) |
| Does the speed advantage survive warm examples? | All three solved 16/16. Scheduled saved 0.036% against examples. Perfect per-request choice saved 1.374%. | [Restored histories](WARM-RESULT.doc.jsonl) |
| Does narrowing the outer mixture save physical uploads? | 20.49–20.91% fewer bytes at 16/16 for both edits and ordinary cached examples. | [Six experts](NARROW-RESULT.doc.jsonl) |
| Can a small feedback edit solve Hemlock? | 2,728 B of offsets solved 16/16 and lost three facts. The safer control ranked second on validation. | [Recurrent feedback](EXCHANGE-RESULT.doc.jsonl) |
| Can later visits use an earlier output to steer a specialist? | 0/16 with delay versus 5/16 without. Best alternative 8/16. All retained 15 facts. | [Output projection](CARRY-RESULT.doc.jsonl) |
| Can selection among these families justify an adaptive compiler? | Only attention qualified across training orders. Stop before training a selector. | [Eligibility and costs](CIRCUITS-RESULT.doc.jsonl) |
| Can a fixed outer expert bank eliminate later transfers? | 15/16 with four or eight experts. Fitted gains reduced every layer error and dropped to 11/16. | [170 entries](BANK-RESULT.doc.jsonl) |
| Does sharing GPU space across all layers preserve answers? | All four half-size sets solved 16/16 after full prompt processing on CPU. None qualified from the start. | [When to restrict](RESIDENT-RESULT.doc.jsonl) |
| Can the same edit first turn on at reply time? | 3/16 from the final marker onward. Supplying a declaration to the ordinary model gave 14/16, then 15/16 with post hoc formatting. | [When to activate](ONSET-RESULT.doc.jsonl) |
| Does one expert set transfer? | Both 64-per-layer sets worked for both edits and four examples. Ordinary calibration preserved the full four-example prediction file. | [CPU transfer](TRANSFER-RESULT.doc.jsonl) |
| Can the GPU stop fetching experts after reading the prompt? | Yes on 96 requests. Uploads fell 61–70% compared with six outer experts. All 3 programs got 16/16. The scheduled edit saved only 1.50% over cached examples. | [Physical placement](PARTITION-RESULT.doc.jsonl) |
| Can existing predictions supply each required field? | 14 of 128 lack an intact field. Perfect assembly permits 113 complete calls. Best actual policy still 59. | [Assistant limits](PIECES-RESULT.doc.jsonl) |
| Can argument selection change the tool choice? | Joint scoring 60 calls, independent 51, retrieval 59. The linked readout gets fewer actions right. | [Joint span scoring](RANGES-RESULT.doc.jsonl) |
| How much fits below 16 KiB per domain? | 57/128 by fitting responses and 38 by fitting weights. Retrieval gets 59. Stop before live serving. | [Signed directions](TAPS-RESULT.doc.jsonl) |
| Does the half bank retain subsequent factual answers? | It lost 5, 6 and 9 complete replies, despite 15/15 on all initial probes. Reject a general substitution. | [Three-part replies](TRIPLES-RESULT.doc.jsonl) |
| Can the expert change wait for the final marker? | It preserved earlier history but scored 0/16 instead of 15/16. | [Expert timing](TURN-RESULT.doc.jsonl) |
| How soon can a readout fill the call? | 61/128 at 6 blocks vs 60 at 48. General requests lost four net. No blanket exit. | [Reading depth](READ-RESULT.doc.jsonl) |
| Can fitting scores identify where to stop? | 56/128 after cross-validation shortened only general calls, the domain down four. Stop. | [Depth selection](READ-FOLDS-RESULT.doc.jsonl) |
| Can the edit wait until the reply? | With a supplied declaration, 16/16 vs 14 ordinary. With fn alone, 1/16. All prompt state matched. | [Reply](REPLY-RESULT.doc.jsonl) |
| Do vocabulary words supply better directions? | 40/128 native, 43 shuffled, 47 generated. Close. | [Vocabulary](LEX-RESULT.doc.jsonl) |
| What if an ordinary program combines methods? | 67/128 from retrieved actions and six-block fields vs 61 best single. Requires both sources. | [Matched controls](CONTROLS-RESULT.doc.jsonl) |
| Can one history support four next-token distributions? | All four reproduced exactly. A 13,876 B readout got 15/16 with 15 facts. Three prompts at two positions. | [Terminal correction](TAPE-RESULT.doc.jsonl) |
| Reploid Grep, code only | 33/36 new old→new→old sequences, one overread in simulation. Given arguments 36/36. | [Grep](SCOPE-TRANSFER-RESULT.doc.jsonl) |
| Shared errors on the assistant calls | 55 missed by both selected decoders, 37 with both value lists wrong. All prediction hashes matched. | [Error audit](FAILURES-RESULT.doc.jsonl) |
| One 12,360-byte edit for 32 actions | 61/128 complete, 117 actions, 15/15 retained. Half of 56 right-action failures had the wrong field count. | [Calls](CALLS-RESULT.doc.jsonl) |
| Is the output-only method stable? | 15, 16 and 15 functions, but keep-08 failed in the third fit. Stop selection. | [Repeat](REPEAT-RESULT.doc.jsonl) |
| Choosing each token given earlier answers | Base copied 138/143. The static correction improved other decisions from 202 to 224 of 279. | [Four programs](CALL-FIT-RESULT.doc.jsonl) |
| First disagreement | Of 67 misses, 12 began with a wrong span under the correct name. 43 involved a field shift or wrong name. | [Positions](EARLIEST-RESULT.doc.jsonl) |
| Separate boundaries and names | 62 calls. Even perfect selection among 77 sources gives 107, missing 20 field lists and one action. | [Position controls](DELIMIT-RESULT.doc.jsonl) |
| Does a grammar fix tool calls? | Four nearest examples rose from 59 to 68, the edit from 61 to 63. Even perfect fields for the predicted actions can give only 115 or 114, respectively. | [Controlled calls](USUAL-RESULT.doc.jsonl) |
| Can agreement certify the answer? | The three-prediction vote gets 71. All three agree on 56, including 12 mistakes. | [Agreement](AGREEMENT-RESULT.doc.jsonl) |
| Can we test a real switch? | The Grep adapter kept 15/15. Repeating training after a reader error reproduced the 12,360-byte packet exactly. | [Grep fit](GREP-RESULT.doc.jsonl) |
| Can a late edit replace full replay on a real GPU? | Each solved 26/36 with three losses each way. Eighteen examples solved 35. Replay of 130 affected tokens restored the conversation. | [Switch](CHAT-RESULT.doc.jsonl) · [Paired results](CHAT-PAIRS.doc.jsonl) |
| Can ordinary code close the gap on the search fixture? | Yes. Check for missing input and interpret once. Four examples then handled all 36 on replay with no extra reads. The late edit handled 31. | [Application replay](LITERAL-RESULT.doc.jsonl) |
| Can an application restore known phrases? | 74/128 for retrieval with six gains and no lost successes. Best corrected edit 70. | [Lookup](LOOKUP-RESULT.doc.jsonl) |
| Would perfect copying suffice? | At most 80/128 on retrieval and 78 on the edit if earlier choices stay unchanged. | [First differing tokens](OUTLINES-RESULT.doc.jsonl) |
| Does extra weight on copying help? | 43 to 37 in the static correction. Both stage-dependent fits got 33 and one lost a fact. | [Output programs](TERMINAL-RESULT.doc.jsonl) |
| Do the edit and its phrase checks fit? | 15,967 bytes including the settings and integrity checks. Both original scores reproduced. | [Recovery](BOOK-RESULT.doc.jsonl) |
| Does whole-call feedback help? | 24/64 with exact reward, 23 with partial credit, 27 continuing token training. Stop both. | [Reward](GROUP-RESULT.doc.jsonl) |
| Does an edit help only while choosing a field? | 25/64 with stage switches. Even perfect token choices between the five outputs reach only 37. | [Choices](FORKS-RESULT.doc.jsonl) |
| Can other vocabulary scores identify the fields? | 30/64 against 29 for a simple offset table. Neither reached 40. | [Vocabulary](SHEAR-RESULT.doc.jsonl) |
| Can likely later words rescue a field choice? | The edit improved from 24 to 35 of 64. Both prompt-based settings peaked at 38, below 40. | [Lookahead](POTENTIAL-RESULT.doc.jsonl) |
| When can we omit the examples? | The validation rule chose the edit twice and solved 76/128 on replay. Estimated savings at 76 were 4.23%, below 5%. | [Domain costs](BY-DOMAIN-RESULT.doc.jsonl) |
| Can the edit and prompting vote on each word? | 39/64 at best with correct answers visible. At most 35 on excluded domains, below 42. | [Mixtures](MIX-RESULT.doc.jsonl) |
| Does replacing argument text in examples fix field choices? | 37/64 using coefficients chosen on other domains, tied with leaving the combined scores alone. Stop this method. | [Example alignment](SPLICE-RESULT.doc.jsonl) |
| Does a long tool catalog force a long prompt? | All 18 signatures and complete help for any two tools fit in at most 948 tokens. Tool choice remains untested. | [Directory](DIRECTORY-RESULT.doc.jsonl) |
| Does separating global and local attention solve the field problem? | 65/128 complete. 117 right actions, 52 of those with wrong fields. | [Query and output](STAGES-RESULT.doc.jsonl) |

The [mechanism note](GEOMETRY.doc.jsonl) explains the original hypotheses and how to falsify them. The tables above record the subsequent evidence. No reserve contributed to any result.

## What can pay for another fit?

Reducing recurrent visits failed the [behavioral comparison](SHORTCUT-RESULT.doc.jsonl). At 36 visits the graph drops 12 of 48 blocks. Time still depends on prefill, the number of generated tokens, caching, branch costs and the final vocabulary projection.

There is a large difference between **reusing** an existing program and commissioning **another** fit. The 16 recorded rank-one [update clocks](../inkling_warp_v14/receipts/direct.jsonl) sum to 335.618 seconds, excluding initialization, validation, activation fitting and final checks. The installed attention-only [reference](receipts/masks01.jsonl) spent 112.303 seconds generating 16 answers. If an extra fit cost just those updates and a new method really saved 25% per set, 192 requests at that batch size would cover the extra cost. A 10% total saving would require 320 requests. These numbers are a sensitivity calculation. No two-pass timing follows from a block count.

[Payback scenarios](PAYBACK-TABLE.doc.jsonl) assume a ready baseline and round up to complete sets of 16. For incremental setup C, baseline time T, fractional time saved s and required net saving t, the number of sets N must satisfy N × T × (s − t) ≥ C. With no extra setup and equal quality, a cheaper schedule pays off immediately. For an actual comparison include fitting, validation, setup, switching, verification and restoration on each side using measured times. Rerun `python3 -B payback.py --upfront 0` to see the already-fitted case.

[Prefix reuse](PREFIX.doc.jsonl) asks a different question about bias-only changes in counterfactual replay. A cache must match a fresh run under the new program. For a product that can activate a change only from the next token, simply keep the cache. The prefix study has a separate decision rule.

## Recount without a device

Run `bash verify.sh` here with Python 3.10 or newer, shasum and cmp. This verifies the frozen source and result manifests and reproduces the tables from recorded events and scorecards. It needs the referenced sibling studies at the same revision. It does not run the model, measure speed again or open any private inputs. Each study links to its separate live procedure. Independent qualification still needs fresh data, a matched strongest alternative and replay.
