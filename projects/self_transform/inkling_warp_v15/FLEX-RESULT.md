# A protected route still has room to move

On the 16 bare coding prompts, **13,291 of 25,152 decisions (52.843%) could individually change expert membership** while keeping the protected factual routes fixed. The relaxed ceiling was 15,338 (60.981%) within the specified bias range. This clears the [20% reachability test](FLEX.md). It establishes room for a search. Whether those choices can carry a useful skill is a separate question.

## What survived a real forward pass?

The [3,160-byte packet](receipts/flex01_witness.bin) changed 3,016 of the 3,072 bias entries on the second and third core visits. All 15,216 ordered top-eight selections on the factual prompts matched exactly. Every final factual logit bit also matched, including on the previously incorrect probe. Unbinding the packet restored the original full model digest and logit digest. Six CPU threads, one resident model. Building the constraints and checking per-slot witnesses took 0.726 seconds excluding capture. The whole study took 361.6 seconds.

## Where the guarantee ends

The shortest-path construction can choose a different offset table for each target position. A single packet cannot necessarily satisfy those choices together. Applying the chosen per-slot offsets across the same **unmodified** coding inputs changed 4,821 memberships (19.167%). That measurement still fixes the incoming states. In actual generation the first changed choice can redirect all later states. No success on coding requests follows from the fraction changed.

With one, two or four demonstrations the per-decision lower bound rose to 62.082%, 64.377% and 67.185%. These contexts include the examples themselves and different numbers of shared prefix nodes. They do not show that a given request's own positions became more controllable.

[Complete bounds and margins](FLEX-TABLE.md) · [Common packet diagnostic](WITNESS-TABLE.md) · [Events](receipts/flex01.jsonl) · [Independent skill test](SMALLFIT.md)

Check FLEX-RESULT.sha256 and run `python3 -B flex_report.py flex01` and `python3 -B witness_report.py flex01`. These recount the recorded bounds and packet checks. Recreating the constraints themselves requires the original public-development procedure and protected prompts. No reserve was used.
