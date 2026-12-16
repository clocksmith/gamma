# Two domains took the edit and four took examples

**The validation rule replayed 76 of 128 calls correctly, six gains and four losses against four retrieved examples with a phrase check.** It missed the [cost screen](BY-DOMAIN.md). At the same count of 76, its estimated model time was 4.23% below the best recorded unedited combination reaching that count. The goal was at least 5% and the predeclared comparison at 74 was less favorable.

[Decisions and timing estimates](BY-DOMAIN-TABLE.md) · [Program and output hashes](receipts/potential01.domain.json) · [Original calls](USUAL-RESULT.md)

## How the six bits were chosen

Each domain received the shorter prompt on a tie in the [unshifted validation counts](POTENTIAL-TABLE.md). Only two domains tied. The attention correction with the short catalog scored six out of ten on inbox and two out of ten on travel. After applying the existing checks to the 128 open calls, using the edit on those two domains cost two inbox successes on net and gained four travel successes. The others used examples.

This rule used the available validation references and checkpoint selection had also seen them. Domain-level development results were known before the rule was frozen. The hand-picked assignment to media and travel would have scored 80. It is not a validated result. The measured rule is an outside application decision. An ordinary unmerged rank-one program has the same option and can use exactly this rule.

## Costs and the strongest alternative

* Using the recorded batches, the selected policy spent 858.62 seconds on prompt processing and generation. Fixed examples took 1,085.72 seconds. The fastest unedited assignment able to solve at least 74 took only 711.52 seconds. That makes the selected policy 20.67% slower at the predeclared minimum. The unedited assignment reaching 76 took 896.55 seconds. The two comparisons answer different questions.
* The alternatives with access to the answers and timings cover 729 domain assignments without the edit and 4,096 with it. They can use the best of the unmodified answer and twelve phrase checks for each combination of prompt and domain. They top out at 76 and 82 respectively. These are upper limits within the listed choices. They are not estimates of live policy quality.
* The 15,967-byte program reconstructs the prompts, correction and checks. Its policy byte is 138. The grading application reproduced all 128 prompt token sequences and checked the replayed calls against their original outcomes. The underlying programs retained all 15 known facts. There was no new test of a running switch.

The timing sums exclude fitting, validation, prompt selection, setting changes, application checks, cache turnover between domains, recovery and verification. This is an estimate on CPU batches from different points in time. It rules out proceeding under the chosen screen. It does not prove a particular speed difference in service.

Two reconstructions took 1.41 and 1.60 seconds, peaking at 559,955,968 and 533,102,592 bytes. Their summaries were identical. Recount with `python3 -B by_domain.py potential01`. See [the manifest](BY-DOMAIN-RESULT.sha256). No live requests or reserved data were used.
