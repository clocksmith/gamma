# Fitting responses recovers nineteen more complete assistant calls at the same size

**The response fit got 57/128, up from 38/128 with the weight fit.** Both used the same file layout with 12,248 to 16,090 bytes per desk. At the level of whole calls, the response fit corrected 20 requests and broke one relative to the weight control. It still trailed retrieval by two and the local FP32 readout by three. [Stop before live serving](TAPS.md).

[Per-domain results](TAPS-TABLE.md) · [Packet digests and paired decisions](receipts/taps.json) · [Source model](RANGES-RESULT.md)

## Where the improvement happened

The candidate fits what the map does to training inputs, accounting for the reconstructed centering vectors. It can refine each signed direction in four rounds. The control fits the original weight coordinates directly. This contrast changes both optimization and target. It does not isolate the effect of a new objective at equal search cost.

The two fits selected 103 and 99 correct operations, respectively. The larger difference concerns **fields**. The response fit produced 62 correct ordered lists against 45. On general requests it solved 19/24, up from 12. On local services it solved 6/20, while retrieved examples solved 11. Relative to retrieval the response fit gained fourteen calls and lost sixteen. The same-domain FP32 comparison only changes the field vocabulary and gets 60.

## What the bytes cover

The six programs together require 85,622 bytes per method. The original 2,413,290-byte FP32 readout covers all six domains together. There is no per-request weight update. This prototype expands one program to between 525,812 and 802,628 bytes of FP32 arrays including the two means. It requires prompt processing, a domain choice and span decoding. This limits any inference about in-place edits.

The original feature capture took 272.010 seconds on Jupiter. The [two source fits](RANGES-RESULT.md) took a further 6.35 to 6.43 seconds together on Mars. Compressing all twelve packets took 1.42 seconds on each of two single-threaded runs. Grading all methods including FP32 in a separate process took 0.78 and 0.77 seconds. Peak process sizes were 559,333,376 bytes during fitting and 322,191,360 while grading. Fitting includes two 2,304-square FP64 Gram matrices totaling 84,934,656 bytes. These times do not include a new model prefill.

All twelve files and grades matched byte for byte between runs. A synthetic packet rejected a flipped bit at every byte. Verify TAPS-RESULT.sha256 and run python3 -B taps_report.py. Only the original open assistant questions were used.
