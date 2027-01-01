# A reversible edit tied an external classifier and beat the tested LoRAs

Inkling 2 Mini routed **994 of 1,024 requests correctly** after a reversible edit to its final output rows. The [sign edit](../bithead/README.md) got 983. The best trained rank-eight LoRA got 828. A classifier outside the model matched 994 at the same 18,496-byte packet size. Unrestricted ridge got 998.

[Interactive comparison](readout.html) · [Scores of all 27 methods](TABLES.doc.jsonl) · [Locked question](PLAN.doc.jsonl) · [Scorer](joint_score.py) · [Reproduce](REPLAY.doc.jsonl)

## What changed?

Each request goes to one of 64 destinations. We taught the assignment using 512 [CLINC150](../bithead/SOURCE.doc.jsonl) training requests, with another 256 for selecting one of four settings per family. The assessment uses different requests from the public development split. We fixed the method before either readout experiment had any assessment scores. Both processes locked their choices before computing assessment features. All 29 corresponding input batches had identical hidden-state digests. The second run also repeated the full 1,024 requests with the edit installed and reproduced every score. This tests supervised routing, with no independent confirmation or claim of improved fact extraction.

FQ01 reinterprets the same 147,456 BF16 words as signed integers and adds an eight-coordinate code to each block. It accounts for the [residual that retains the original words](../fold/README.md) while fitting. Subtracting the code and reversing the permutation restores the original BF16 bytes. No original weight array is required for undo. The program, decoder and scale convention are required. Giving these to an external scorer reproduced FQ01 exactly.

| Method | Serialized bytes | Correct | FQ01 corrected | FQ01 newly missed |
|---|---:|---:|---:|---:|
| FQ01 | 18,496 | 994 | — | — |
| Rank 8 LoRA, FP32 | 75,840 | 828 | 169 | 3 |
| Rank 15 LoRA, four bits | 17,944 | 873 | 127 | 6 |
| Rank 64 LoRA, FP32 | 606,272 | 981 | 18 | 5 |
| BF01 | 18,496 | 983 | 20 | 9 |
| External E8 | 18,496 | 994 | 3 | 3 |
| External ridge | 590,144 | 998 | 3 | 7 |

Both programs passed the predefined five-point test against all eight rank-four and rank-eight comparisons. FQ01 improved 51 intents, tied 13 and lost none against the best rank-eight arm. Its least gain was 16.21 points. The largest adjusted one-sided sign-test probability for FQ01 was 1.78 × 10⁻¹⁵ after a single Holm correction over 16 comparisons. The rank-15 and rank-64 comparisons are descriptive, as are comparisons against direct classifiers. The 13-item lead over rank 64 falls below the five-point target. The training objectives and wall times differ even though settings, labels and representations were matched.

## What does writing the edit buy?

The measured advantage is over particular bounded-rank corrections. In-place execution alone explains none of it. The external lattice classifier used the same preparation algorithm without retaining the old scores and traded three mistakes for three others. Its serial readout on cached features averaged 23.73 µs against 36.20 µs for FQ01. A simple direct binary classifier scored 991 at 8.73 µs. Using the external lattice codes inside the model without accounting for the preserved words got 991 and changed one unrestricted probe. The fitted edit changed none of the 16 probe winners, including one initial mistake.

All 100 checked transitions took at most 2.110 ms on CPU, median 1.863 ms. They alternated two encodings of the same task and an empty state. Every transition verified 294,912 bytes. The final digest matched all 921,867,264 original bytes of the head. Decoding uses a 589,824-byte FP32 view and shared codebook. The two-site recurrent model needs its own measurements. The original four-policy confirmation and the separate transfer material remain sealed.
