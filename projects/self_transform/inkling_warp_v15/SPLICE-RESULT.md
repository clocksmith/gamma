# Words around a field helped the edit less than supplying examples

**The best alignment transferred 37 of 64 validation calls across domains, tied with using the examples and the edit together without alignment.** No setting reached the required 40. Stop this use of fitting sentences as templates.

With the attention edit alone, matching the surrounding words and copied phrases improved the transferred score from 24 to 29. The length control reached 26. That leaves three calls over the control and the [decision rule](SPLICE.md) required five. Four examples without an edit already scored 35. The apparent gain to 38 with a combined prompt used all six domains for coefficient selection. Choosing on the five other domains instead fixed four and broke four against the combined prompt alone.

[Matched table](SPLICE-TABLE.md) · [Paired validation flags](receipts/potential01.splice.json) · [Original scores](POTENTIAL-RESULT.md)

## What the comparison measures

This is a replay on recorded paths with the correct previous tokens supplied. Every choice has to be greedy for a complete path to count. Each omitted domain was excluded only from coefficient selection. The model and edit had already seen the tasks. The scoring pass needs the source demonstrations. It never consulted a reserved example, ran a tool call or generated an answer in a new context.

Enumeration agreed with the computed probabilities at 714 prefixes to within 4e−16. Two single-threaded replays on Mars returned identical bytes in 2.01 and 1.63 seconds, peaking at 540,557,312 and 542,261,248 resident bytes. These costs include loading the tokenizer and validating the payload. They exclude the original inference. Verify SPLICE-RESULT.sha256 and run `python3 -B splice_score.py potential01` to reproduce the table.
