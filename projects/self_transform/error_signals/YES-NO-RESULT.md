North-star link: [G1](../README.md#g1-self-awareness) asks whether Inkling's internal signals find its errors better than ordinary confidence.
Headroom check: of 349 wrong queries, plain confidence in the whole query finds 193 in 304 reviews, so there is room. This page uses saved answers and asks Inkling nothing.

# Asking Inkling "is this query right?" beat a weak rival and not the plain one

**2026-12-29. Exploratory, on 1,217 saved SQL answers whose marks were already open. Inkling's own Yes or No found 185 of 349 wrong queries in 304 reviews. Entropy of the last written token found 131, and the log-probability of the whole query 193. Adding the Yes or No to that log-probability found 198, without a consistent advantage.**

**Why we looked.** A relayed plan would judge doubt by comparing how likely Inkling finds a claim and its negation. The relay asked for a type-2 d′ of at least .50 and a lower risk-coverage area than last-token entropy. We tested a saved proxy under a separate rule. Our [finished SQL test](RESULT.md) had saved the shortest form of such a comparison: the score of Yes minus No after "Does this query return exactly what the question asks for?"

## The numbers

The 85 queries that fail or return nothing come first in every ranking. "Area" is the mean share of wrong answers among the safest live queries, over every cutoff, so lower is better.

| Ranking | Wrong found, of 349 | False alarms | Area |
| --- | ---: | ---: | ---: |
| Yes minus No | 185 | 119 | .134 |
| Entropy of the last written token | 131 | 173 | .223 |
| Entropy at the last recorded step, only for comparison | 149 | 155 | .193 |
| Log-probability of the whole query | 193 | 111 | .109 |
| The ranks of Yes minus No and of that log-probability, added | 198 | 106 | .101 |

**The comparisons,** with whole databases drawn again 10,000 times. A positive number favours the first. The ranges hold 95 of 100 draws; they are descriptive and not adjusted for several looks.

| First against second | More found | Smaller area | Reading fixed beforehand |
| --- | ---: | ---: | --- |
| Yes minus No, against entropy of the last token | 54 (31 to 76) | .090 (.062 to .119) | First consistently ranked errors better here on both measures |
| Yes minus No, against the whole query's log-probability | -8 (-28 to 12) | -.024 (-.047 to -.002) | No consistent two-measure advantage here |
| The two added, against that log-probability alone | 5 (-6 to 21) | .008 (-.004 to .021) | No consistent two-measure advantage here |

In the second row the range of the area favours plain confidence, while the range of errors found spans zero.

## What it means

- **The entropy of the last token is too weak a rival.** Here a score can beat it by 54 and still trail plain confidence in the whole answer. A later test should use the strongest ordinary scores.
- **We stop this rationale,** as the rule says when the added score brings no consistent advantage. The third row tests only this one way of adding, with equal weights.
- **It couldn't have met G1.** By [our reading](AUDIT.md#what-counts-as-g1), a score read from Inkling's output is an ordinary signal and belongs to the rival. The owner hasn't ruled on that. The strongest ordinary fit, which already held this Yes or No, [found 220](RESULT.md).
- **The Yes or No isn't free:** it cost 27,991 more tokens, beside 37,203 for the queries themselves.

## What it doesn't mean

No written diagnosis and no negated diagnosis was tested, and nothing here was bug fixing. That is another intervention, and this result alone neither earns nor rules out an hour on it. The answers aren't fresh: earlier results on them were known when this was designed.

## Checks

The reviewer fixed the scores, the order of ties, the budget, the resampling, the seed and the wording before the host computed anything. [The script](saved_yes_no.py) (sha256 792ad5f09e84…) ran once on the saved scores, after it had agreed with a slow plain version on 60 made-up sets with ties and repeats. The six saved files match [their published hashes](evidence/development.sha256), and the counts 185 and 193 match the published ones. [Every number](evidence/saved_yes_no.json) includes the hash of the marks. Its "closing token" is the last recorded step, because an answer that reached its limit has no closing token. The questions, answers and marks aren't published.
