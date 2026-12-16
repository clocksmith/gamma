# Native vocabulary references trail both controls

**Programs built from the language model’s own output words completed 40 of 128 requests. Permuting the coordinates gave 43 and generating a dictionary of signs gave 47.** The native programs miss both parts of the [frozen rule](LEX.md). Close this encoding.

[Per-domain scores and sizes](LEX-TABLE.md) · [Training and reconstruction](receipts/lex01.jsonl) · [Paired grades](receipts/lex01.scores.json)

The loss was visible before evaluation. Native entries left 13.36% of fitted field response energy unexplained, versus 8.12% with permuted columns and 7.54% with generated signs. The same order held for actions. A common permutation preserves all inner products among the dictionary rows. This test changed their alignment to the input states. It cannot settle whether other uses of the model’s vocabulary would work.

The [signed direction fit](TAPS-RESULT.md) solved 57 requests. Native references fixed four and lost 21 against that program. Retrieval got 59 and the original uncompressed final-state decoder got 60. Grading used complete ordered tool calls with the broad domain supplied.

## Cost and scope

Each method used 82,942 bytes across six programs, 11,430 to 16,256 bytes apiece. Expanding a program produced an additional 506,880 to 783,360 bytes of FP32 maps. The pinned output matrix has 200,058 rows of 2,304 BF16 numbers. Expanding the training dictionary to FP32 temporarily costs about 1.84 GB, even when the words themselves are already available. The six-thread worker peaked at 4,238,268 KiB for all three methods. It spent 27.66 seconds preparing, fitting and rebuilding them, including 5.35 seconds fitting with the native dictionary.

All 18 packet and expansion hashes were checked. Grading twice on Mars reproduced the same 55,040 bytes. This reused the [existing prefill and linked decoder fits](RANGES-RESULT.md). No change ran inside the live model, no serving time was measured and no reserved data was used.
