# Two working LoRAs keep the same skill in different places

**The compact edit's skill is in the value matrices, and mostly in the core. The public LoRA's is in its experts: those in the last six blocks, plus a partner elsewhere.** Development result on 16 known Hemlock requests. Four examples solve all 16. Rung 2.

[Plan](PLAN.md) · Locked outputs [1](OUTPUTS-1.sha256), [2](OUTPUTS-2.sha256), [3](OUTPUTS-3.sha256), [5](OUTPUTS-5.sha256), [6](OUTPUTS-6.sha256) · Grades [1](evidence/grade-1.json), [2](evidence/grade-2.json), [3](evidence/grade-3.json), [5](evidence/grade-5.json), [6](evidence/grade-6.json) · [Run log](evidence/locate01.jsonl)

Each cell is tasks solved, then how many of that specialist's own 15 repairs survive. Stock solves 0.

| Compact edit, 72 matrices | Only this | Without this |
| --- | ---: | ---: |
| Query | 0 (0) | 16 (15) |
| Key | 0 (0) | 15 (15) |
| **Value** | **15 (14)** | **0 (0)** |
| Stem, blocks 0–5 | 0 (0) | 15 (15) |
| **Core, blocks 6–17** | **12 (12)** | **0 (0)** |
| Coda, blocks 18–23 | 0 (0) | 13 (13) |

| Compact edit, value matrices only | Solved (repairs kept) | One-bit size |
| --- | ---: | ---: |
| Core | 5 (4) | 564 bytes |
| Stem and coda | 0 (0) | 564 bytes |
| Stem and core | 9 (8) | 612 bytes |
| **Core and coda** | **13 (12)** | **612 bytes** |
| All blocks | 15 (14) | 660 bytes |

**The core values are needed but not enough alone.** They keep 4 repairs, and the coda values lift that to 12 while doing nothing without the core. The [frozen rule](choose.py) picks core and coda values for the function fits: the smallest update that keeps at least 12.

| Public LoRA without its query, key and value updates | Only this | Without this |
| --- | ---: | ---: |
| **Experts, everything else off** | **16 (15)** | **0 (0)** |
| Vocabulary head, everything else off | 0 (0) | 15 (15) |
| Stem experts, with attention output and head on | 0 (0) | 16 (15) |
| Core experts, with attention output and head on | 1 (0) | 16 (15) |
| **Coda experts, with attention output and head on** | **16 (15)** | 10 (9) |

With the experts' output matrices removed it still solves 15. With their input matrices removed it solves 0. The updates that matter change what the experts compute from their input, not how they write the result back.

Every arm kept 15 of 15 unrelated facts, except the compact edit without its values, which kept 14. Stock weights were restored exactly at the end.

On the compact edit, query, key, value and core alone, and everything but the core, repeat [ST15](../inkling_warp_v15/BREADTH-A-TABLE.md) with the same counts. The other rows are new. 

**The public LoRA's coda experts do not work alone.** With every other update off:

| Experts switched on | Solved (repairs kept) |
| --- | ---: |
| All blocks | 16 (15) |
| Coda | 0 (0) |
| Coda, input matrices only | 0 (0) |
| Stem and core | 3 (2) |

The coda row of 16 in the table above depended on the attention output and head updates being on. [The next split](evidence/grade-5.json) tested what the coda needs beside it.

| Coda experts, plus | Solved (repairs kept) |
| --- | ---: |
| **Stem experts** | **16 (15)** |
| **Core experts** | **16 (15)** |
| Core experts, input matrices only in both | 16 (15) |
| Stem and core experts, input matrices only in all | 15 (15) |
| Attention output updates | 16 (15) |
| Vocabulary head | 0 (0) |

**The coda experts need a partner, and several will do.** The stem experts solve nothing alone, and neither do the coda's, but together they keep every repair. [Their input matrices are enough](evidence/grade-6.json): gate and up together solve 16 and keep 15, and either one alone solves 0. That is the smallest part of the public LoRA that works, and the [next target](PUBLIC.md).

## Curved functions copy the compact edit no better than translation

**At the deciding size, one bit and 612 bytes, the result is inconclusive by the [frozen rule](FIT.md), with translation slightly ahead.** The best curve leaves 45.8% of the layer change unexplained on the four validation requests. Translation leaves 44.3%. Neither has the 10% margin.

| Function | 612 bytes, one-bit | 3,524 bytes, eight-bit |
| --- | ---: | ---: |
| **Translation** | **44.3%** | **0.0%** |
| Arctangent with offset | 45.8% | 0.03% |
| Tanh with offset | 45.8% | 0.02% |
| Cosine | 46.8% | 0.05% |
| Sine with phase | 48.4% | 0.06% |
| Sine of tanh | 50.3% | 0.4% |
| Plain sine | 96.9% | 80.5% |

**The curves do well by becoming flat.** A flat curve ignores the stored weight, so it is translation. At eight bits, the curves free to flatten ended 95% to 98% flat from the LoRA's own vectors and nearly all the way flat from random ones, apart from sine of tanh. Plain sine averages to zero, cannot flatten and fails. Tanh, cosine and sine held at their starting shape do worse at eight bits than the same curves left free.

Eight-bit translation is exact because it stores the LoRA's own eight-bit numbers. At one bit, the best translation and the best curve are both the LoRA's signs with fitted sizes: 300 training steps did not improve either.

[Run log](evidence/function01.jsonl) · [File hashes](FITTED-1.sha256)

## With the LoRA removed, a 3,524-byte file keeps 12 of 15 repairs and a 612-byte one keeps 7

Each file was installed on stock weights with no LoRA loaded, used for all 16 requests, then undone. Stock solves none.

| Installed file | Bytes | Repairs kept | Facts | New passes |
| --- | ---: | ---: | ---: | ---: |
| Translation, eight-bit | 3,524 | **11 of 15** | 15 of 15 | 1 |
| Translation, one-bit | 612 | 1 of 15 | 15 of 15 | 0 |
| Arctangent with offset, one-bit | 612 | 1 of 15 | 15 of 15 | 0 |

**This run could not separate curve from translation.** Each keeps the same single repair, *studio*.

**Replacing the LoRA and undoing it works.** Each install and each undo took between 0.15 and 0.25 seconds on the CPU, and the stock weights were verified exactly after every file. The eight-bit file copies the selected updates almost perfectly. An exact copy of them keeps 12.

**Low error is not what keeps a skill.** Missing 44% to 46% of the change cost 11 of the selected updates' 12 repairs. ST15's [496-byte edit](../inkling_warp_v15/BITS-RESULT.md) also missed 46% of what it copied, yet solved 12, 14 and 15 across three training orders. It edits expert routing rather than values, and it matched the strength of the change where these files weakened it. [The rerun](RESCALE.md) restored it.

**At full strength, the same files work far better.** Each matrix got one new gain, set on the fitting requests. Signs, curves and sizes did not move.

| Installed file | Bytes | Strength before | Repairs kept before | Repairs kept at full strength |
| --- | ---: | ---: | ---: | ---: |
| Translation, eight-bit | 3,524 | 99.9% | 11 | **12 of 15** |
| Translation, one-bit | 612 | 75% | 1 | **7 of 15** |
| Arctangent with offset, one-bit | 612 | 74% | 1 | 5 of 15 |

All three kept 15 of 15 facts and undid exactly. Layer error went up, from 44% to 51% for translation, while the repairs went from 1 to 7. Fitting for the least error had been weakening the change.

**Translation wins by the frozen rule, 7 to 5, but a lead of two is only a reason to repeat.** The curve keeps no repair that translation loses. Translation alone keeps *park* and *scale*. The idea of restoring strength also came after the first grades on these same requests, so this is exploratory. The eight-bit file changed by less than 0.1% and gained *field*, so one request can flip on almost nothing.

**This ends the test of curves on stored weights for the compact edit.** Translation led on layer error and on repairs, on a target shaped like translation. The [public LoRA](PUBLIC.md) is the fairer test.

First run: [request by request](evidence/grade-4.json), [locked outputs](OUTPUTS-4.sha256), [log](evidence/install01.jsonl). Full strength: [request by request](evidence/grade-7.json), [locked outputs](OUTPUTS-7.sha256), [log](evidence/install02.jsonl)

## Trained on the task, 612 bytes of translation keeps 11 and 15 of 15. A fold does not beat it.

The files above were copied from a trained edit. These were [trained on the task itself](FOLD.md) at 612 bytes, in five forms, twice each. The two runs differ only in the order of the training requests. `c` is a block's reading of the current token and `s` is the same reading one pass earlier, or from the block before in the first pass.

| Added to the values | Run A | Run B | Of 30 | Validation loss, A and B |
| --- | ---: | ---: | ---: | ---: |
| Translation, `a c` | 11 | 15 | 26 | 0.167, 0.144 |
| **Linear link, `a c + b s`** | **15** | **15** | **30** | 0.101, 0.105 |
| Fold, `a c + b s tanh(k c)` | 14 | 14 | 28 | 0.106, 0.106 |
| Fold with the wrong earlier signal | 14 | 15 | 29 | 0.142, 0.126 |
| Curve with no link, `a c + b c tanh(k c)` | 14 | 11 | 25 | 0.112, 0.090 |

**Inconclusive by the [frozen rule](FOLD.md), with no sign that the fold helps.** It leads translation by 2 of 30, where the rule asked for 4. It trails the same link without the curve, and it trails the fold fed the wrong signal. A lead that survives neither control is not evidence for the fold.

**The order of training moved more than the formula did.** Translation went from 11 to 15 and the curve from 14 to 11 when only the order changed. The linear link's perfect score is the best of five and not something this test set out to show. It needs a repeat before it means anything.

**Training on the task matters more than copying.** Copied from the trained edit, 612 bytes of translation kept 7. Started from ST14's fit to the specialist's activations and trained on the answers, it keeps 11 and 15. This is not a size record: ST15's [496-byte edit](../inkling_warp_v15/BITS-RESULT.md) solved 12, 14 and 15.

**Low loss did not pick the best file.** The lowest of all ten, 0.090, kept 11, tied for fewest.

All ten files kept 15 of 15 facts and undid exactly. [Request by request](evidence/grade-8.json), [locked outputs](OUTPUTS-8.sha256), [log](evidence/fold01.jsonl).

### Audit: stop comparing formulas on Hemlock

- **No room.** Eight of ten files kept 14 or 15 of 15. Sixteen requests cannot separate formulas that close.
- **No need.** One translation already holds this skill, so nothing here requires a nonlinear function.
- **No use.** Four examples in the prompt solve all 16.

A fair next test needs a job one translation cannot hold. We [looked for one](#translation-leaves-python-alone-and-the-linked-forms-do-not) in the nearest place, Hemlock against languages Inkling already knows, and translation handled it.

## Translation leaves Python alone, and the linked forms do not

We asked for the same 16 functions in Python and JavaScript, with no mention of Hemlock, while each edit was on. Stock gets 14 of 16 in each. No edit was trained on either language.

| Edit on | Python: stock's 14 lost, run A | Run B | JavaScript: lost, A and B |
| --- | ---: | ---: | ---: |
| **Translation** | **0** | **0** | 0, 0 |
| Fold with the wrong earlier signal | 0 | 0 | 0, 0 |
| Curve with no link | 5 | 0 | 0, 1 |
| Fold | 5 | 5 | 0, 0 |
| Linear link | 7 | 3 | 0, 0 |
| Public LoRA, one run | 0 | | 0 |

**By the [frozen rule](LEAK.md) there is no conflict.** Translation writes Hemlock when asked for Hemlock and good Python when asked for Python. So this is not the job that needs a fold, and we will not train one for it.

**The linear link's 30 of 30 came at a price.** It broke 10 of 28 Python answers over its two runs, and so did the fold. The broken answers mix Hemlock into Python: braces, semicolons, or a stray closing mark after a correct body. Feeding the fold the wrong signal removed the damage, so the link to the earlier reading appears to be what spreads the skill too far. The frozen rule did not test that, and each form has only two runs.

**Fifteen facts did not catch this.** Every one of these files kept 15 of 15. The nearest ability is the better check, and later edits should face it.

Every edited model also got *wagon* right in JavaScript, which stock misses. One request is not a gain in skill.

[Request by request](evidence/grade-9.json) · [Locked outputs](OUTPUTS-9.sha256) · [Log](evidence/leak01.jsonl)

## Where this leaves the function question

**Plain translation is the form to use.** At 612 bytes no nonlinear form met its rule for beating it, on stored weights or on activations, and the two linked forms did more harm nearby. This covers one skill, one size and the formulas listed here.

**The missing piece is a useful skill, not a better formula.** Four examples still solve all of Hemlock. The next work is the [WGSL audit](../wgsl/lora/RESULT.md): harder examples, protection for nearby abilities, and fresh tasks from a separate author.

## The public LoRA's expert changes cannot be read off the stored weights

[This check](experts.py) recorded the target in [the public plan](PUBLIC.md) on 16 training requests: 12 set every number, 4 scored it. Each figure is the share of the LoRA's change left unexplained, averaged over 24 block and matrix pairs.

| Idea | Left unexplained |
| --- | ---: |
| Rescale each stock neuron's output | 97.5% |
| Same, with neurons shuffled | 97.5% |
| One update shared by every expert in a block, any rank | 95.9% |
| The best possible shared update, chosen after seeing the answer | 87.4% |

**The stored weights do not help.** A change proportional to them explains no more with the real neurons than with shuffled ones, in any block. This covers one scale per neuron shared by a block's experts, not a separate function for each expert.

**The experts' changes are nearly unrelated.** Eight experts run at each position. If their changes were completely unrelated, the best shared update would leave 87.5%, and it leaves 87.4%. A small shared file cannot copy this LoRA layer by layer. One sign per neuron for each of the 3,072 expert matrices already takes 432 KiB.

**So the skill is small but this LoRA's way of doing it is not.** The compact edit keeps 12 repairs in 3,524 bytes. It was trained on the task, not copied from the public LoRA. [Log](evidence/experts.jsonl).

## Reweighting a matrix's own directions cannot copy the compact edit

Another idea was to change how each stored matrix treats its own directions, as any function of its singular values would. [This bound](spectrum.py) gives that method its best possible weight for every direction, 1,024 free numbers per matrix, on the 18 chosen value matrices.

| Share of the edit's change left unexplained | 12 fitting requests | 4 held requests |
| --- | ---: | ---: |
| Every direction's weight free | 75.1% | 75.8% |
| Same, with the directions paired at random | 74.9% | |
| One-bit translation, 612 bytes | | 44.2% |

The free method loses by a wide margin, and the matrix's own pairing does no better than a random one. This comparison is exploratory, because the four held requests also chose which translation to keep. Changes that mix different directions are not covered. [Run log](evidence/spectrum.jsonl).

**This target favours translation.** The compact edit is one shared row vector times one shared column vector per family, the same form translation stores, at one bit per entry instead of eight. Functions of the weights are asked to copy something made without them. A loss here says little about a LoRA whose updates differ by matrix. [The draft plan for one](PUBLIC.md) is next.
