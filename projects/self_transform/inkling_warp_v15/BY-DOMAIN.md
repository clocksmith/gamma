# When does a domain need examples?

**An edit plus phrase check gets 70 calls and four retrieved examples plus their check get 74.** They solve 85 between them. That rules out a 13-call lead for any selector limited to their two answers. A more modest question remains. Can we leave examples out of some domains without reducing accuracy? These choices are visible to any conventional adapter. All comparisons here are ordinary external controls.

## Information already seen

The [128 open requests](BOOK-RESULT.md) have been examined, including the scores of the two settings by domain. The best per-domain assignment would reach 80. The edit did better on media and travel and tied on general. Choosing those domains by hand would overstate performance. Freeze the rule below before collecting [the 64 validation paths](POTENTIAL.md) for the two programs together. These paths already contributed to choosing the original attention checkpoint. This exercise cannot establish independent generalization or promote the project.

## Six bits

For each of the six known domains, count how often a whole reference path is greedy on validation under the original grammar. Use the unshifted attention and four-example conditions only. Retrieval gets that domain if it solves more paths. Give ties to the attention edit because it uses the smaller prompt. Do not use timing, field repairs, expected probabilities, earlier development answers or the combined condition to break ties. This is a fixed application rule with no learned controller. It does not reopen the [failed autonomous selector](REPEAT-RESULT.md).

Use the resulting six bits instead of the one-byte setting in the [existing file](BOOK-RESULT.md), keeping the original length, checksum procedure and prompts. Bit zero is agenda. A one requests setting 23 and a zero setting 6, in order of the six entries in DESKS. Keep the rule as a separate version of the program format. A loader must reject an earlier file. Offset by 128 to keep the stored bytes disjoint. Verify all 128 input token lists and compare every reconstructed call against its previous score. A shared loader, tokenizer, domain input, expanded tables, attention factors and host logic are dependencies.

## What a cheaper rival could do

Sum measured prompt and decoding seconds only for previously recorded whole batches of a domain. Count raw input tokens, actual prefix tree nodes, output tokens and the largest single batch of history. Treat time as a replay estimate only. No assumption that changing a request or batch preserves the other timings.

Give the ordinary rival the best possible per-domain choice of catalog, one example per operation, or four retrieved examples. Allow the original calls and all 12 automatic phrase checks for every prompt. A second comparison also permits the attention program. These alternatives see all development answers and timings. For a fixed prompt and domain, maximize count because all checks reuse that batch and their host costs are excluded. Enumerate the remaining choices. Report the fastest combination reaching each target, and the maximum count if none can. Both oracles are biased. Include the two fixed policies as runnable controls.

Only consider a real timing comparison if validation chooses **both** programs, application accuracy matches or beats 74, the time estimate saves at least five percent against the fastest unedited combination reaching 74 and the best unedited count is no higher than the chosen count. Show the comparison against the same assignment available to standard rank one. Even a screen pass would miss training, validation, routing, loading, construction, host checks, state changes, cancellation, checking and cleanup. Include all of them, short-prompt rivals, other adapters, outside parsers and the equal-policy control before making a serving claim. No deployment.

## Reproduction

Run `python3 -B by_domain.py potential01 BUNDLE DESKS OPEN_DIRECTORY TOKENIZER USUAL01` twice on the grading host after collecting the validation paths. Store the matching public summaries under receipts. Run `python3 -B by_domain.py potential01` for the public recount. Use a single CPU process, at most 60 seconds and one GiB per run. No new model call or reserved case. Keep closing evidence even on a miss.
