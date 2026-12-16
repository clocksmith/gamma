# A delayed correction solved zero functions against five at the same size

**Retire this attempt to send one number per layer from one core visit to the next.** All four arms preserved the 15 factual answers. The best native score, 8/16 with a direct rank-one correction on the output projection, was below the required twelve. Every arm kept all three recurrent visits.

[All measurements](CARRY-TABLE.md) · [Fixed procedure](CARRY.md) · [Events](receipts/carry01.jsonl)

## The timing comparison

Both 3,016-byte programs read a scalar from the projected output of the same layer. Using the previous visit required 6,672 stored scalars at peak and yielded [no native parses](receipts/carry01_echo1.score.json). A separate translator recovered seven fully correct functions. Reading from the current visit needed no earlier scalar and gave [six native parses](receipts/carry01_current1.score.json), five of which passed all 324 arguments.

The [ordinary input to the projection](receipts/carry01_head1.score.json) gave eight parses, all correct. The [constant output shift](receipts/carry01_offset1.score.json) got zero, including with translation. Every response in all four groups ended within the limit. These were genuine failures of the requested output, independent of truncation.

## Choosing an intervention

The validation loss on correct continuations was 0.26061 for the constant shift and 0.26168 for the ordinary projection. Selecting the smaller loss produced the zero score. Even choosing the best development outcome after the fact would have stopped this family. A future way of selecting a program should include executing complete validation responses, with the extra generation cost charged.

Jupiter spent 1,958.52 seconds on this single six-thread run with peak RSS of 28,869,048 KiB. All four model digests and base factual logits recovered exactly. Recount via [verify.sh](verify.sh) and CARRY-RESULT.sha256. No data from the reserve entered this experiment.
