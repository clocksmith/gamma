# Self-Transform working revision

[Read the 15-page draft](working.pdf) · [Claim and scope](CLAIM.md) · [Number trace](claims.md) · [Original release](../../../docs/papers/self-transform-matched-state/README.md)

**Draft, for independent review.** One argument connects the optimizer
forks and weight programs. Give the control access to progress already
made. On handwriting that means letting the classifier and all its step
sizes keep learning. On range generation it means letting a formatter
read numbers already present in the answer. Both comparisons change which
part of the improvement we can credit to the proposed mechanism.

The paper's new evidence is in section 6. It separates the initial
half-precision study, integer rollback checks, regression replay, new
range cases, and a development test of decision and format composition.
The 500-byte program has a real implementation result. Neither an
advantage over the strongest alternative nor learning to edit better
is established.

## Build and verify

From this folder in a full checkout, run `bash verify.sh` with Python 3.10+,
Node 22, Poppler and Tectonic with its TeX resources already cached.
It checks both frozen v1 files, the v3 and v4 logs, counterfactual
corruption tests, paired results, generated numbers, page count, references
and rendered text. For the original comparator replay, see
[verify-reference.sh](../inkling_warp_v3/verify-reference.sh). Remeasuring
GPU timing requires the pinned hardware runtime.

The source of this revision is source.py with abstract.tex, inkling.tex
and conclusion.tex. It derives the unchanged optimizer sections and figures
from the frozen archive. The rendered source and PDF go into build/.
No release files are replaced. Do not upload this working copy. The source
archive and preview in the release slot remain the v1 snapshot.

## Review status

| Check | Status |
| --- | --- |
| Pinned release and checked endpoint medians | Verified by source.py |
| Reproducible comparisons and limits | [New code and receipts](../inkling_warp_v4/README.md) |
| Independent blind range author and scorer | [Frozen inputs and rule](../inkling_warp_v4/SEAL.md) |
| Independent manuscript review | Open |
| Comparable economics including cached demonstrations and tuned adapters | Open |
| Model-generated programs and matched strategy evolution | Untested |
| Author sign-off and submission | Open |
