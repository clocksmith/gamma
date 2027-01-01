# A 500-byte program undid itself in 56 ms. A formatter matched its gains.

On 16 new synthetic records, a bounded integer coupling raised Inkling
2 Mini's exact range answers from **3 to 11**, with eight fixes and no
losses (paired one-sided sign p = 0.00390625). Reformatting the unedited
model's first two digit runs fixed exactly the same eight items. Both
methods retained all eight arithmetic controls. Neither changed the set
of correct numeric endpoints. A direct rule on the two JSON fields solves
all 16 without a language model. Use that rule for this contract.

[Locked comparison](SEAL.doc.jsonl) · [Complete answers](fresh/predictions.jsonl) ·
[Independent score](fresh/score.json) · [Cost and paired results](summary.json)

## What changed from IQ03

On the 48 regression cases [IQ03](../inkling_warp_v3/README.md) matched the
prior 30/48 edit and reversed exactly. During a [new strict-packet profile](profile2.jsonl)
support scoring consumed 25.267 of 25.449 undo seconds. Key readbacks
cost 22 ms and factor uploads under 1 ms. The first profile stopped
for provider use. No time from that attempt contributes to the total.

Instead of storing examples and regenerating keys, LP04 carries 112 signed
coordinates of the mean entry key per site. They retained 54.5% and 65.6%
of squared energy at layers 22 and 23. Three magnitude bits gave direction
cosines of 0.730 and 0.807. The two token IDs point into the installed
readout. The [compiler](compact.mjs) uses the strict supports only. The
[operator](compact.wgsl) updates actual integer weights in device memory.
It adds a rounded offset to the first coordinate conditioned on the second,
then to the second conditioned on the updated first. Invert by subtracting
in reverse order. Reject unsafe moves before writing.

| Same four supports | Realized weight distance | Mean token loss |
| --- | ---: | ---: |
| Unedited | 0 | 0.381535 |
| Sparse translation | 0.1768 | 0.268648 |
| Coupled lifting | 0.1779 | 0.268653 |
| Scalar interval exchange | 0.1768 | 0.379423 |
| Three-shear rotation | 0.3461 | 0.379653 |

The [development study](dev.jsonl) holds input directions fixed. The
realized rotation moves farther. All four maps restored exact quantized
codes, scales and serving views. The scalar map swaps adjacent finite
intervals, since a strictly increasing bijection on an ordered finite set
fixes every value. The rotation computes its angle from the edit program
and uses rounded, reversible integer shears. These tests neither establish
a benefit from nonlinearity nor rule out other searches. Only the preselected
coupled operator entered the fresh evaluation. Applying rotation and lifting
in opposite orders gave different matrices. Clearing and replaying the
survivor reproduced its standalone state.

## Cost and scope

One [held-out pass](fresh/blind1.jsonl) measured 329.1 ms to apply and
56.3 ms to undo including SHA-256 checks. Without hashing, dispatch and
completion took 14.4 and 9.3 ms. Both arms used 2,128 prompt tokens
including retention. Generation took 93.35 s base and 82.20 s edited
in fixed order. This is a single timing with different output lengths.
There is no speedup claim. The method needs no support replay on a switch,
but construction still needs four examples and the installed model.
There is no original-weight backup in the blind runner. The 28.3 MB
integer lattice sits beside the FP16 views. This restores the quantized
starting representation and cannot recover the original native bytes.

The old 25/48 LoRA and 16/16 four-shot results are on different records.
This experiment did not time cached prompting, resident LoRA or tuned
diagonal scaling under matched conditions. Neither a storage victory nor
general self-improvement follows from a smaller fitting loss.

## Did a decision improve?

[Development contract](DECISION.doc.jsonl) · [Development inputs and labels](decision.json) ·
[All responses](decision-run1.jsonl) · [Scores](decision-summary.json)

A second 500-byte program contrasts four labeled cases at the first
answer position. It uses the difference between the mean directions for
NO and YES, the same two sites and the same coupling. It was fitted without
combined cases. The question is whether both authoritative fields are
top-level integers. In each combined case, missing evidence requires NO.
Otherwise the answer must be an exact JSON range string.

| Development comparison | Correct / 8 | Missed refusals / 4 | False refusals / 4 |
| --- | ---: | ---: | ---: |
| Base decision | 7 | 1 | 0 |
| Decision edit | 7 | 1 | 0 |
| Both programs, decision | 7 | 1 | 0 |
| Four uncached examples, decision | 8 | 0 | 0 |
| Base, combined request | 3 | 1 | 0 |
| Both programs, combined request | 3 | 1 | 0 |
| Base decision followed by serializer on YES | 4 | 1 | 0 |
| Fixed predicate followed by serializer on YES | 5 | 0 | 0 |

On item 4 the only offset was nested under meta. The unedited model
said YES and the classifiers kept that answer. Examples changed it to
NO. On item 6 the serializer used start=9 instead of offset=500, even
though a correct eligibility decision allowed serialization. The stack
reproduced all eight original combined outputs. All four complete records
had unquoted results in the combined prompt.

Program removal restored the serializer hash, replay of the classifier
matched its independent state, and full removal recovered both sites and
the reset response. These checks verify the mechanics only. Model and
predicate routing scores reuse recorded component outputs. They do not
measure an online scheduler. The model classified eligibility, while the
experimenter fixed the mapping to actions. Four-shot generation used 1,376
prompt tokens vs 624 for the unassisted decisions. The eight records are
development data. With one baseline miss the required net gain of two
was impossible. The exact observed tie still matters. No adaptation over
time or model-authored program was tested.

## Decision

Scoped evidence for fast exact inversion with better formatting relative
to unedited generation. The formatter tie, perfect direct rule and weak
decision evidence leave Rung 3 open. This configuration is closed.
The next discriminating test would use counterfactual pairs differing in
only the source of one decisive fact. Fit each contrast at the fact itself
instead of averaging final answer keys across unrelated records. Qualify
base headroom and a positive control on separate data first. Require
accuracy on both members of each fresh pair, with unchanged false
refusals. Do not promote on support loss.

[Offline verification and byte accounting](REPLAY.doc.jsonl) · [One manuscript](../manuscript/README.md).
Cloud spend was $0.
