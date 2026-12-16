# Does a settled core predict a cheap final decision?

**Ask whether the model's own repeated expert selections can identify answer positions where it can spend less computation.** Reusing an old answer vector and a static list of frequent experts both [missed their screens](ALLOWANCE-RESULT.md). Here every selected expert is evaluated on the current input. Only the last six layers can get narrower. The decision uses the computations before those layers on this individual token.

## Predict the effect of a local change

Use the 16 continuations already produced by the [fresh GPU specialist](DEVICE-RESULT.md). All passed native execution. Verify prompt, token stream, log, packet and checkpoint digests. Reproduce the specialist on CPU and count differences between its full-width decisions and the GPU continuation. Exclude the first answer token from the allocation. Its prediction happens during prefill. The 668 remaining positions include the final stop.

For each answer position, branch the input as in [TWIGS](TWIGS.md). Four copies have exactly the same visible past and individual self entries. No copy can influence any other copy or future token. All five paths have unmodified width through 42 visits. Save the eight selected experts for each of the three visits to each repeated layer. Check agreement among all copies through visit 42. Keep the first two, four, six or all eight in each of the last six layers of the respective copies, preserving order and normalizing to sum eight. Require all full-copy argmax decisions to agree and the maximum logit difference to stay below 0.05. Repeat the first case exactly. Restore the full model and factual probes.

At each position the target is the full CPU decision on the same visible history. Count argmax changes and the margin by which the shortened path's winner beats the full decision on the shortened logits. This is a stability test. Another response can be equally good or better. The CPU evaluates all eight before applying a narrower mixture. The histories are those of the original full execution. Untested effects include changes to later cached rows, changes to execution cost and complete generated quality.

## Give the selectors exactly the same budget

The proposed score counts shared expert IDs between visits two and three in each core layer, summed over 12 layers. Give the two-expert tail to the highest two thirds of scores rounded up. Use the full eight otherwise. This costs at most four evaluations on average in each tail layer before selection overhead. It requires temporary storage for 96 one-byte IDs per lane and a sum. Reporting all positions sorted by score is deliberately favorable. It uses the distribution of later scores to set the cutoff. It cannot run unchanged at request time. No outcomes inform the ordering. Ties use descending SHA-256 of 151970/case-index/position.

Use the original first eight requests for references, then compare on the other eight. Report the following ordinary controls under the same budget.

* Uniform four, random allocation averaged over 100 seeds from one stream, and earlier positions first.
* Highest preceding token logit gap, or the largest mean difference between eighth and ninth selection scores on the last core pass.
* Previous token lookup. Use the probability that two experts preserved the decision after that input token on the reference eight, with one extra hit and miss each. No updated counts on the comparison set.

Report earlier overlap, increase in overlap, and the cosine between inputs to the last repeated expert layer on visits two and three separately. No substitution of a secondary winner. Also give the oracle the actual narrow result for every decision, selecting unchanged ones first and then the smallest penalties. Uniform two, six and eight give additional sensitivity points.

## Stop

Even the oracle must avoid at least two percentage points of changes relative to the best matched control. Overlap itself must avoid at least one point and reduce mean margin loss by at least 20% with strictly positive improvement. Otherwise close the trigger. A passing result only warrants a fixed causal threshold and an independent free-generation test. The static widths are controls regardless of the trigger decision.

Verify SETTLE.sha256 and dependencies. Use the [pinned one-model CPU setup](SMALLFIT.md) and original private device01 folder on Jupiter. Run python3 -Bu settle.py with six threads, 52 GiB maximum RSS, 24 minutes and a one MiB log limit. No new training, state sharing across users or reserve inputs. Recount via python3 -B settle_report.py settle01 on Mars. Additional checks before inference cover input digests, overlap extrema, vector indexing and oracle solutions against exhaustive subsets.
