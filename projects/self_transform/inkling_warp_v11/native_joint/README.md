# Recover the starting projection and its LoRA from the active weights

**All 120 AntiLoop projections returned both inputs exactly.** Across 622,854,144 weights, the decoder recovered every initial binary16 word and all 34,996,224 bytes of the published rank-32 BF16 factors in their original order. Four separate encoders did this. The decoder ran in another process with access to the installed array, the public format and the fixed decoder. It received no saved starting projection, factor bytes or outside correction tape. We tested one projection at a time.

A resident program normally needs the original factors to undo a merge. Here the factors themselves remain available inside the weight array while the model is specialized. Thus an application could export the adapter after losing its source. Keeping compressed factors separately and an ordinary [430-byte inverse index](../native_gauge/) preserves the normal merge exactly and is usually simpler. An application that can fetch the factors again on demand already avoids keeping them resident.

## How much does a turn buy?

The complex method pairs low bits on a square and chooses quarter turns using a 16-state trellis. We fitted the coefficients by searching 96 candidates for each of three codes on generated patterns, then fixed them before measuring Inkling. The binary controls use 16 and 64 states. The numbers in their names describe trellis sizes.

* The complex code reduced squared disturbance from the ordinary merge by **15.63% to 19.47%** against direct placement across five families. Against the 16-state binary code the reduction was 0.60% to 6.33%.
* The 64-state binary code caused less disturbance in all five families. It took 168.51 seconds to install across the 120 matrices, compared with 131.54 seconds for complex coding and 73.29 for direct placement. Returning the original projection and adapter with the complex code took another 81.76 seconds. These are sequential CPU measurements.
* The test required at least 5% less squared disturbance than every eligible single-array control on every family. **The complex method failed that test.** All four methods passed the joint recovery and pooled precision checks. The worst individual direct-placement matrix reached 1.25067 times ordinary error, slightly above the 1.25 family limit assessed on pooled norms.

Every active weight preserved the BF16 cast of the ordinary FP16 merge. The FP16 weights themselves changed. This checks a numerical representation. It does not establish token agreement, task improvement, restoration of a higher-precision source, or a switching-speed advantage. The 1,245,708,288-byte figure covers the selected matrices only. Encoding used 24,293,196 compressed adapter bytes, 22,691 index bytes and 440,832 framing bytes inside them. There is no 512-byte specialist claim here.

[Protocol](PLAN.doc.jsonl) · [Finite map](FORMAT.doc.jsonl) · [Search](TRAIN.doc.jsonl) · [Measurements](TABLES.doc.jsonl) · [Independent scoring](joint_grade.py) · [Reproduction](REPLAY.doc.jsonl)
