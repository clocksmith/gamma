# Most errors came before or between copied tokens when the earlier answer was supplied

**Given the correct preceding answer, unedited Inkling made five errors on 143 value choices and 77 errors on 279 other choices.** A fivefold weight on value tokens did not beat the plain output correction on either measure. These 422 choices come from 64 validation requests. They do not measure complete calls or a model that must recover after an earlier mistake.

[Selection table](CALL-FIT-TABLE.md) · [Protocol](DECISIONS.md) · [Recorded run](receipts/choice01.jsonl)

| Selected program | Value tokens /143 | Other decisions /279 | Total /422 |
|---|---:|---:|---:|
| Base | 138 | 202 | 340 |
| Static | 135 | 224 | 359 |
| Static with higher value loss | 135 | 217 | 352 |
| Stage and operation | 130 | 214 | 344 |
| Stage and operation with higher value loss | 135 | 219 | 354 |

## What this tells us

Supplying the preceding answer also supplies the correct action, role and earlier fields by the time the model starts a value. The grammar allows only literal spans from the request. Deciding to stop a value, start a field or end a call counts among the other decisions. A wrong role can elicit a perfectly copied span from the wrong place. An omitted field has no chance to produce a copy error. The [earlier failures](CALLS-RESULT.md) and the high conditional copying score can therefore coexist.

The simple static correction reduced mean validation loss from 0.80825 to 0.49301. Additional conditioning helped within the high-weight pair on total decisions by two, with no change to the value count. Evaluating all four choices on complete answers is necessary before inferring any utility. None of the reference histories can be supplied at that stage. Selection used only validation loss and the first minimum across eight epochs.

The shared trace took 692.23 seconds for 192 fitting and 64 validation requests. The four fits took 4.74 seconds together, rounded from the table. This comparison used six CPU threads. Both full checkpoint and factual-logit checks matched their original hashes after capture and after program selection. Retention with a program active is a separate check. No new evaluation data were opened.

Recount with python3 -B choice_report.py choice01. The [manifest](CALL-FIT-RESULT.sha256) also fixes each packet and its 939-byte dictionary. The development inputs, per-token features and model are absent from the receipt.
