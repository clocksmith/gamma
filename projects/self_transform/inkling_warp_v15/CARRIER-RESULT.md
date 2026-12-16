# A stronger reader closes the old gap and opens another

**Subtracting a training mean after two visits recovered 157 additional development word tags, enough to pass the original third-visit score.** Applying the same search budget at the third visit still wins by 47 words and two complete sentences. No pass can be removed on this evidence.

| Coding of the word state | Validation words /959 | Development words /1,182 | Exact development sentences /80 |
|---|---:|---:|---:|
| Two visits, original reader | 624 | 803 | 0 |
| Two visits, centered | 751 | 960 | 3 |
| Three visits, original reader | 748 | 952 | 2 |
| Three visits, projection removed | 786 | 1,007 | 5 |

The second-visit centered choice gained two complete sentences over the new third-visit choice and lost four others. The projection variant scored 958 after two visits. The first-visit winner recovered 893 words but zero complete sentences. All comparisons use the same forward states. [Full table](CARRIER-TABLE.md) · [Design](CARRIER.md)

The normalized second-pass states put 84.7% of training energy in their mean vector. The corresponding third-pass fraction was 43.5%. This motivated both the subtraction and projection controls. Learning a linear readout on the new normalized coordinates changes the classifier. The [644-word bound](CELLS-RESULT.md) concerns the **original frozen head** in its two-state plane. Both results can hold together. No evidence here attributes a language-generation advantage to centering.

These are classifier results on previously studied English EWT documents. The largest packet is 14,613 bytes, including a 4,608-byte vector of half-precision statistics. Every prediction came from serialized bytes. The 10.78 seconds for all 22 fits and predictions exclude the earlier 304.95 seconds for the full CPU feature extraction. No direct early-exit execution or fresh generalization is established.

## Recount

The first report reader required the older completion record to have exactly two fields. The worker also recorded seconds and peak memory. [The reader for this run](carrier_replay.py) checks those two fields before using the original selection and scoring logic. The [event and prediction hashes](receipts/carrier01.jsonl) and reader fix were committed together before grading. The original full-depth validation decisions and scorecard reproduced exactly. Only the six fixed or validation-selected arms received grades. No reserve access.

Check CARRIER-RESULT.sha256 and dependencies, then run `python3 -B carrier_replay.py carrier01`. For selection alone add `select`.
