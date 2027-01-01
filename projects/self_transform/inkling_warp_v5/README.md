# Two ways to teach a local convention to Inkling 2 Mini

A 500-byte edit at two attention outputs changed no decisions. A 52-byte
swap in the input vocabulary changed six. **The same six corrections were
available by substituting two words in the input.** A learned lookup table
also solved the task. This is reversible specialization with a known
simpler substitute. It does not establish a better editing strategy.

## Recounting the earlier claim

The [independent rescore](iq03.json) computes the range from the original
input fields and the arithmetic from the question. A separate [comparison](format.json)
applies LP04's deterministic formatter to these same archived base replies.

| Known regression sample | Base | Formatter | IQ03 | Bytes | Full undo |
| --- | ---: | ---: | ---: | ---: | ---: |
| Strict | 3/24 | 14/24 | 15/24 | 444 | 25.52 s |
| Tensor | 6/24 | 14/24 | 15/24 | 415 | 25.33 s |

The two incremental endpoint corrections were strict item 14 and tensor
item 24. The same eight arithmetic inputs appear in both sets. Every arm
of the IQ03 replay retained all eight and the additional division probe.
[Original timing and quantized-state verification](../inkling_warp_v3/README.md)
still fail the three-second target. A different 500-byte program in
[LP04](../inkling_warp_v4/README.md) shortened verified undo to 56.3 ms on
another sample. That program tied the formatter on every item.

## Does the record have authority?

Two training pairs and six development pairs hold the numbers constant
within each pair. The source label alone determines the decision. The base
has no way to know the arbitrary convention. Four examples supply it.
The comparison asks which representation conveys that information. No
admission decision here affects real records.

| Approach | Exact / 12 | Fully correct pairs / 6 | False refusals | False approvals |
| --- | ---: | ---: | ---: | ---: |
| Quantized base | 6 | 0 | 6 | 0 |
| Four examples | 12 | 6 | 0 | 0 |
| Tag lookup | 12 | 6 | 0 | 0 |
| Paired contrast at layers 22–23 | 6 | 0 | 6 | 0 |
| Swap two pairs of input embeddings | 12 | 6 | 0 | 0 |
| Rewrite the input tags | 12 | 6 | 0 | 0 |

[Qualification](qualification.json) passed before fitting. The
[direction fitted from two differences](EDIT.doc.jsonl) separated the four
supports by sign at both sites but changed zero generated labels. Its
verified undo cost 110.19 ms. We closed that configuration before
testing a [different representation](SWAP.doc.jsonl).

The second program exchanges the rows for birch and approved, and for
cedar and denied. It stores four 32-bit token IDs, a four-byte version,
16 bytes of model fingerprint and 16 bytes of checksum. Its GPU kernel
exchanges packed pairs of half-precision values without arithmetic.
The inverse is the same permutation. No weight snapshot is saved.
The verifier read back four rows (18,432 bytes), retained hashes and
zeroed the host bytes. The exchange used a 20-byte command and a
four-byte dummy binding. These are logical sizes, excluding alignment,
driver and compiler allocations. The test also initialized LP04's shared
28.3 MB lattice and its serving views for comparability.

The first launch stopped before prediction because an allocation included
padding. The corrected runner uses the logical stride. [The recorded run](a2.jsonl)
spent 28.58 ms preparing and checking the dictionary, 1.65 ms installing
it and 1.20 ms reverting it, including checks. These are single observations.
The swapped rows and all eight arithmetic replies passed the checks.
On a separate collision probe an input already marked approved changed
from YES to NO, since the reverse mapping gives it the old birch vector.
A scoped text rewrite avoids that cost. The permutation is useful as a
control for what the model already knows how to do.

[Independent answer counts](alias.json) · [Frozen development gate](GATE.doc.jsonl) ·
[Joint contract](COMBINATION.doc.jsonl) · [Working paper](../manuscript/README.md).

## Reproduction

Run `bash verify.sh` here with Node 22 and Python 3.10+ for a CPU-only
recount. This checks the answer lock and the independently authored case
and scorer files, then reconstructs the comparison from generated text.
It checks recorded digests and the intervening states. It cannot remeasure
device timing or independently read back the GPU.

For a device replay use a private copy of the [pinned v4 runtime](../inkling_warp_v4/REPLAY.doc.jsonl)
with the same existing local checkpoint, Doppler build, isolated reserved
GPU and live-service guard. `prepare.py` rebuilds the four runners in a
disposable copy with v4 adjacent. Stage the files listed by the corresponding
SHA-256 manifest, taking common kernels, serializer and supports from v4.
Keep answer files off the device. Set MODEL and WATCH_GPU_PID as in v4.
Run each command in a fresh staging directory with unused output paths.

```sh
bash run.sh qualify q1.jsonl
bash run.sh edit edit1.jsonl
# For alias, first apply instrument.py to a private copy of node_modules.
bash alternative.sh alias a2.jsonl
# For combine, use instrument.py and cache.py on a fresh private copy.
# Stage prompts.json as new.json. The digest-pinned strict-range adapter
# goes in ../reversible-runtime-specialization-20261211/ as in combine.inc.
bash alternative.sh combine c2.jsonl
```

The historical preparation runs, including the no-prediction stride
failure, remain separate. No adapter or checkpoint download is part of
these scripts. Replaying the same cases supplies a regression check only.

## A new combination, tested on six previously unseen pairs

[Protocol](COMBINATION.doc.jsonl) · [locked responses](c2.jsonl) · [scores and costs](combo.json)

The 52-byte permutation and 500-byte serializer were fitted separately.
The code, control and inputs were pinned at `dc5a8eccf`.
We installed both together. No fitting request demonstrated both behaviors.
The independent author supplied six pairs with new numbers. One member
requires NO and the other a JSON string giving the inclusive range.
We committed the complete GPU trace at `2a60d5d72` before opening the key.

| Procedure | Correct / 12 | Complete pairs / 6 | Requests | Prompt tokens | Generation (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Base | 6 | 0 | 12 | 1346 | 34.46 |
| Four policy examples, uncached | 6 | 0 | 12 | 2786 | 193.47 |
| Rewrite source only | 7 | 1 | 12 | 1346 | 42.27 |
| Rewrite plus historical LoRA | 6 | 0 | 12 | 1346 | 47.54 |
| Both weight programs | 9 | 3 | 12 | 1346 | 43.29 |
| Ask eligibility first, then serialize with both edits | 9 | 3 | 18 | 1323 | 45.03 |
| Same two steps with rewrite only | 6 | 0 | 18 | 1323 | 50.31 |
| Reformat those same replies | 9 | 3 | 18 | 1323 | 50.31 |
| Lookup plus inclusive-end calculation | 12 | 6 | 0 | 0 | No generation |

In a [separate timing diagnostic](DIRECT.doc.jsonl) on Jupiter's CPU,
preparing the dictionary, parsing the 12 inputs and computing all
12 answers took a median 14.98 microseconds per batch of twelve
across 31 block means. [Receipt](direct.json). This excludes process
startup and network transport. It demonstrates the practicality of code
on this schema, without claiming a model inference speedup.

The direct edit, staged edits and staged formatter passed exactly the same
records. Every arm withheld all six unauthorized answers. All six replies
on eligible records were well formed with both edits. Three had wrong
numbers. For offset 2451024 and length 8192, both edits together ended at
2459207 instead of 2459215. For 98976 and 1024 the model ended correctly
at 99999. Single-pass and staged compositions passed their development
checks. The strongest applicable baseline still solved every case.
A lookup can learn this convention from the four examples without a model.

After scoring, we also applied the same fixed formatter to the one-call
arms. This [exploratory check](postprocess.json) improved the rewrite from
7/12 to 9/12 and LoRA from 6/12 to 9/12. Each matched the exact set of
correct records from the joint edit. The prompt with examples returned
YES on the six eligible inputs, leaving the formatter no numbers to use.
The examples taught only policy, so this does not compare against a
prompt demonstrating the whole output contract.

We verified the survivor after removing the embedding exchange first.
Its two projection hashes matched installing LP04 alone. Both removals
restored the starting quantized codes, scales and views, all four original
embedding rows, and a fresh unedited answer. The two programs occupy
552 bytes together. The extra Q16 copy of the current weights still costs
28,311,552 bytes beside the FP16 views. There are 18,432 bytes of scales,
73,728 bytes of key buffers and 43,008 bytes of factors. These are logical
allocations. They exclude temporary verification readbacks. The whole run
peaked at 921,848 KiB process RSS, which cannot identify peak device memory.

Dictionary setup took 31.18 ms. Verified installation took 1.86 ms for
the swap and 47.91 ms for the serializer. Verified removal took 1.53 ms
and 60.56 ms respectively. These are sums of component operations only,
excluding the extra survivor audit. The 2,218,848-byte historical adapter
took 14.46 ms to prepare, 7.95 ms to activate and 8.30 ms to detach.
It did not pay for the same hash checks. Adapter training, serializer
fitting and model load are outside these times. The example arm supplied
only decision demonstrations. The runner used the wrong API to check for prefix caching. Each
timing includes prefill and decode, with different response lengths and
fixed run order. No matched-training, peak-memory or speed win follows.

### Cache comparison

The first [separate measurement](REPLAY-NOTE.doc.jsonl) was interrupted by
provider activity after ten responses. We excluded it from timing.
The [complete measurement](cached.json) matched all 12 original replies
byte for byte and reused 205 tokens on 11 of 11 subsequent requests.
The generation context reported 104,498,792 allocated bytes.
Context preparation took 16.68 ms, the first request 16.24 s and the
remaining requests 124.67 s together. Generation totaled 140.90 s versus
193.47 s uncached. These are fixed-order observations, without a repeated
throughput trial. The 6/12 result tests demonstrations of eligibility
alone, not demonstrations of a combined output. A cache allocation and
a packet length are different quantities.

## Who writes the swap?

The [free-text compiler](DISPATCH.doc.jsonl) was given a written local policy,
then ordinary arithmetic, the reverse policy and more arithmetic.
The program accepts two source tokens in order, or KEEP. It received no
examples and no semantic feedback. For the first policy Inkling wrote

```
approved source: gold
rejected source: silver
```

The required command was `gold silver`. It also named the right sources in
reverse order for the reverse policy, again with labels. The runner refused
both. The first arithmetic block got KEEP. The second received two lines
naming "no records" as both sources. Only one of four commands was valid.
No weight write occurred. All four arithmetic answers remained correct.
The routed model had the same 3/8 policy decisions as the base. A parser
for these specific policy templates plus a text rewrite got 8/8. The four
specifications cost 12.52 s to interpret. We closed this free-text
configuration without adding a parser for the replies.
[Raw outputs](d1.jsonl) · [Recount](dispatch.json).

### Restricting the action language

On a [new development stream](CHOICE.doc.jsonl) Inkling scored all three
one-token decisions independently from each written policy. The four
choices were green first, KEEP, blue first and KEEP. The base got 4/8
records and two full pairs. The model-directed swaps got 8/8 and all
four pairs, preserving 4/4 arithmetic replies. The same model-directed
rewrite and the fixed policy reader each got 8/8. The selection calls
alone took 20.23 s. Installing and verifying the two swaps took 1.28
and 0.89 ms, and undoing them took 1.13 and 1.30 ms. The harness chose
the edit syntax, timing of restoration and allowable actions. It did not
provide the correct mapping to the model. This is evidence for a narrow
controller. The cases and the output vocabulary changed, so this is
not a controlled estimate of the benefit of constraining generation.
[Trace](h1.jsonl) · [Recount](choice.json).

### Choosing combinations on the same checkpoint

The [integration test](STREAM.doc.jsonl) expanded the menu to six actions and
ran five blocks in sequence. The unedited model chose an action from
the written specification before handling each block. Its solver saw
the requested response type without the source mapping. The harness
reversed edits between blocks. Scores below are complete answers out of
two. Text implements the same choice with substitution and formatting.
Fixed reads the specification grammar directly.

| Requested | Chosen | Base | Weights | Text | Fixed |
| --- | --- | ---: | ---: | ---: | ---: |
| Green, decision only | Green and format | 2 | 2 | 2 | 2 |
| Green and format | Green and format | 1 | 2 | 2 | 2 |
| Arithmetic | No edit | 2 | 2 | 2 | 2 |
| Blue and format | Blue and format | 1 | 2 | 2 | 2 |
| Format only | No edit | 0 | 0 | 0 | 2 |

Both combined blocks produced exactly the right string and refusal.
The first extra edit was unnecessary. The final missed edit left both
ranges wrapped in JSON objects. The model therefore passed 3/5 action
choices and 8/10 responses, identical to the text control on all ten.
These are development cases, not a statistical test. The fixed control
solved all ten. **The six-action selector failed its gate.** This retires
that selection rule, without changing the three-action result.

Thirty target-scoring calls cost 64.48 s. Response generation took 26.97 s
for weights, 27.08 s for the matched text procedure and 27.65 s with a
fixed policy reader. The fixed procedure avoids the selection calls.
Every edited block recovered its starting rows and projection hashes.
Removing the exchange in a combined block left the exact independently
installed serializer. [Raw stream](m1.jsonl) · [Recount](stream.json).

### Additional replays

Run `dispatch.py`, `cached.py`, `choose.py` and `stream.py` after `prepare.py` to rebuild
the supplemental runners. As with the earlier measurements, use private
copies and match each SHA-256 manifest. The diagnostic `observe.py`
instruments the cached runtime copy for dispatch, choice and the mixed stream.
It records a predicate's return and never changes eligibility. The
original runs used one scratch installation for multiple phases. We
separated those directories and restored that scratch installation to
its previous hashes. All four phase manifests then verified individually.
The live serving process ran separately.

```sh
bash dispatch.sh dispatch d1.jsonl
bash cached.sh cached k2.jsonl
bash choose.sh choose h1.jsonl
bash stream.sh stream m1.jsonl
```

The capability field in d1 is invalid. It tests a property of a raw
model handle on a scoped session. [The dedicated replay](CACHE.doc.jsonl) uses
the scoped session API and checks the cached results against all twelve
original replies. Only this replay can establish actual prefix reuse.

To repeat the CPU reference, run `python3 direct_cost.py` in this folder.
The archived timing came from Jupiter after the GPU run finished.
For a fresh cache measurement begin with unused output names. The
uninterrupted replay and original partial attempt are distinct.

## What these results allow

The same checkpoint can represent several behaviors. The mixed stream
keeps each downstream request fixed across arms except for the indicated
input substitutions. The inputs or the weights communicate a convention. Neither
the combined result nor the dispatcher compares learning algorithms over
time. They cannot establish improvement in the way the system learns.
An adaptive-editor experiment would need tasks where a fixed decoder,
a field rewrite and an ordinary adaptation baseline leave errors, with
matched construction costs and genuinely new policies. Keep the present
cases closed for that purpose.
