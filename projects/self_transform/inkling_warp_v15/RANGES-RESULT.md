# Joint span scoring gets 60 complete calls from the prompt states

**Allowing typed arguments to affect the tool choice fixed eleven requests and lost two.** It took the same output program from 51 to 60 correct calls on 128 open requests. Retrieval with examples had 59. The difference of one hides 15 gains and 14 losses. There is no decisive accuracy win.

[Full comparison](RANGES-TABLE.md) · [Case indicators and hashes](receipts/ranges.json) · [Frozen rule](RANGES.md)

## What changed

Grouping contiguous input words and deciding their role jointly with the operation gave 66 correct field lists, seven more than the independent version. It also **reduced** correct operation choices from 109 to 102. Both versions copied the right values in order on 79 requests. Neither supplied a correct field list on any of the [14 requests](PIECES-RESULT.md) that lacked an intact required field among all 57 preceding methods.

All six desks share one FP32 readout. The linked version solved 18/24 in general but only 6/20 on local services. Four retrieved examples solved 11/20 there. The result meets the predeclared criterion for attempting compression and misses the 72-call accuracy threshold. This changes one control. It does not train a policy to choose among alternatives.

## Costs

The outside program needs **2,413,290 bytes** including the domain map, names, coefficient arrays and two centering vectors, plus its digest and loader. It sees the correct broad domain. It uses the existing base model's frozen states at each word and at the prompt boundary and generates no further tokens. No weights were edited. A standard external structured decoder can apply the same program.

The original [feature extraction](../inkling_warp_v12/slot_calls/OUTSIDE.md) took 272.010 seconds on Jupiter for training and development together and produced 30,265,344 bytes. The following are additional single-thread CPU costs on Mars for the **two** fits and their evaluation, including Python startup, reading both partitions and checking hashes. They give no end-to-end serving comparison.

| Repeat | Both fits | Peak RSS | Grade both | Peak RSS |
|---|---:|---:|---:|---:|
| First | 6.43 s | 564,183,040 B | 0.73 s | 377,372,672 B |
| Second | 6.35 s | 564,232,192 B | 0.72 s | 377,847,808 B |

The two runs gave identical program hashes and identical grades. Direct enumeration over 1,484 paths across five small cases reproduced the partition, gradients and maximum within 1e-10. A synthetic fit recovered all 32 actions with both spans after serialization. Check RANGES-RESULT.sha256 and run python3 -B ranges_report.py. No generated request was sent to a service. No reserved data were used.
