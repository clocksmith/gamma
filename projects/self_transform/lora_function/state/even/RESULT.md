# An ordinary cut of #3 does as well as our file, and it is smaller

**`k512b4` ties with `r2b4`, by the rule [fixed before any rival answered](PLAN.md). It is not the best choice at its size.** `r2b4` keeps the two strongest directions of #3 in every matrix, 4 bits a number, and nothing more. It got 119 of 120 right to the file's 118, in 405 fewer decode steps, from a file 8% smaller. Both files are coded the same way, by [compact.py](../../compact.py). The file's one extra idea, choosing how many directions each matrix gets, bought nothing here.

**The other four cuts do not run.** The plan stops as soon as one ordinary cut is not beaten.

[Locked answers](OUTPUTS.sha256), pushed before they were read · [Reader](read.py) · digest `d428daa8feb437553fb23e335eea80ed0d1289a061dad3d8072efde39a4302d9`

| The same 120 questions | Stock | #3 | `k512b4` | `r2b4` |
| --- | ---: | ---: | ---: | ---: |
| Right | 119 | 118 | 118 | **119** |
| Gained, lost against stock | | 1, 2 | 1, 2 | 1, 1 |
| Decode steps | 50,494 | 28,340 | 29,455 | **29,050** |
| Share of #3's step saving kept | | 100% | 95.0% | 96.8% |
| File size, bytes | | | 524,160 | **484,264** |

**How close it is.** The two gave the same answer on 119 questions. `r2b4` took fewer steps on 34, more on 36, and the same number on 50. The middle 95% of the gap runs from 1.8 steps a question in the file's favour to 10.3 in `r2b4`'s, so neither is faster by the rule. The one answer between them is the question in set 19 where 10 steps matter. That was the file's only miss of its own. `r2b4`'s only miss, in set 12, is one that #3 and the file share.

**What `r2b4` shows, and what it does not.** It was written into the stored weights in the same way as our file, and the worker found every byte restored at the end. It is as right as stock in 42% fewer steps. **That is not a pass of the [fresh test](../fresh/RESULT.md).** The test was frozen for `k512b4`, which failed it by one. Swapping in the cut that happened to get one more right, on questions that are now open, would be picking the winner after the race. A claim for `r2b4` needs its own blind test.

**So a small cut of #3 can be written into the weights and taken out exactly, and it does not need a different rank for each matrix.** It still used our coder and our way of writing it in. We have not tried a cut with ordinary rounding. What this skill lacks is a reason to do it: [three worked examples](../examples/RESULT.md) gave stock 89% of our file's saving on the open questions.

**The full cost,** filled in as the plan asks:

| | Written into the weights | Merged by our installer, as #3 is here | Kept apart |
| --- | --- | --- | --- |
| Extra memory in use | none | a second copy of the 120 matrices, 1,896,873,984 bytes | its own small matrices |
| Extra work a step | none | none | two more products a matrix, not measured |
| In and out, a batch of 12 | 5.5 s for `k512b4`, 6.6 s for `r2b4` | 0.2 s for #3 whole | not measured |
| Undo | exact, checked | exact, checked | nothing to undo |

*Added 2026-12-31:* "None" holds on our runner, which already keeps the weights in float32. On a runner that keeps BF16 in memory, holding these 120 matrices as float32 takes 948 MB more, by arithmetic. [Rounded to BF16](../../weights_only/ROUNDTRIP.md), 81.5% of all their weights equal the original again, and whether the skill survives that wasn't tested.

`r2b4` shared the machine with other runs, so its seconds are not compared with the file's.

**A LoRA trained at this size is not needed now.** The plan asks for one only if the file beats the cuts. No rented GPU is requested.

**Limits.** One skill, one wording, one level of effort and one ordinary cut. A tie does not show that the two are equal. `r2b4` was not asked the nearby questions.

**Next.** Later skills start from one rank everywhere, in the same coder. A different rank for each matrix has to beat that on open questions before it is used in a blind test.
