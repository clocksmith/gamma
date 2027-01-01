# Is the routing improvement driven by one domain?

Both reversible readouts beat every one of the eight primary rank-four and rank-eight controls in **all ten CLINC150 domains**. The advantage can shrink to **2.08 percentage points** in a domain, below the five-point target used for the whole panel. The best edit tied or lost to other methods on several domains.

This sensitivity check follows the [original scores](../route/README.md). We knew individual outcomes before fixing the [coarser analysis](PLAN.doc.jsonl). No additional model calls, tuning or new requests. The observations remain one set of 1,024 public development requests under one assignment of destination tokens.

[Counts and all mixtures](TABLES.doc.jsonl) · [Per-destination corrections and regressions](verdict.json) · [Domain membership](mapping.json)

## What survives grouping

The predeclared comparison used one sign per intent. Here each domain casts a single vote based on its total correct, allowing related intents within a domain to move together. Under the assumption of independent fair signs across non-tied domains, ten wins give a one-sided probability of 1/1,024. All 16 comparisons have this outcome, giving a Holm-adjusted value of **1/64**. A shared model or a common dataset construction procedure could correlate even these domains.

Each domain keeps its original mix of requests. With arbitrary weights across domains, every gain is a convex combination of the ten individual gains. Even a control allowed to choose the best of the eight fitted alternatives **using the answers in each domain** got 830/1,024, compared with BF01 at 983 and FQ01 at 994. The narrowest lead came in small talk, with 95/96 against 93/96. This proves a strictly positive gain over that menu for any such weighting. It says nothing about a different mixture within a domain.

## Where the advantage ends

The four-bit rank-15 adapter lost to FQ01 on ten domains and tied BF01 on one. Against the strongest trained rank-64 alternative FQ01 won four domains, tied five and lost one. In banking it got 137/144 against 139/144. Both FQ01 and direct E8 got 994 overall and split the domains 2/6/2. A label-informed choice among external classifiers reached 1,001. Only the original eight controls belong to the adjusted family. There is no superiority claim over all adapters or direct classifiers.

## Reproduction

Run **bash verify.sh** in this directory with Python 3.10 or later. It recomputes the intent counts and both sign analyses from the two archived prediction files. The ten-unit reference enumerates all sign assignments and checks the exact binomial probability. The separate counters include all choices and all ties. Membership uses the [authors' file](https://raw.githubusercontent.com/clinc/oos-eval/828f8093932c8fe6ca7936c3d2e52903b1c523de/data/domains.json) for [CLINC150](https://aclanthology.org/D19-1131/) by Larson et al., [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). We keep indices into the selected 64-intent roster. To verify this derivation provide the unmodified file using the DOMAINS environment variable.
