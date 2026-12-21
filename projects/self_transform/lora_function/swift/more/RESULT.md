# Swift rank 4 saves thinking that no one number saves

**Rank 4 goes on.** On 240 fresh questions it took 18.1% fewer decode steps than stock and lost two answers net. The best simple setting kept every answer and saved 1.8%. The cap matched to rank 4's steps lost 18 answers. All three conditions of the [plan](PLAN.md) hold.

[Locked answers](OUTPUTS.sha256), pushed before the key was read · [Grades](evidence/grade-more1.json) · [Grader](grade.py) · [Validity check](valid.py)

| 240 fresh questions, thinking level 0.2 | Right | Newly right | Newly wrong | Decode steps | Share of stock | Close |
| --- | ---: | ---: | ---: | ---: | ---: | :---: |
| Stock | 238 | | | 38,371 | 100% | yes |
| Swift rank 4, 3.2 MB | 236 | 1 | 3 | 31,411 | 81.9% | yes |
| `push-19.95`, best simple | 238 | 0 | 0 | 37,666 | 98.2% | yes |
| `push-19.0` | 238 | 0 | 0 | 37,833 | 98.6% | yes |
| `cap-160` | 223 | 0 | 15 | 34,276 | 89.3% | no |
| `cap-133`, matched to rank 4 | 220 | 0 | 18 | 30,993 | 80.8% | no |
| `cap-120` | 207 | 0 | 31 | 28,896 | 75.3% | no |
| `cap-100` | 178 | 1 | 61 | 25,123 | 65.5% | no |
| `cap-80` | 152 | 0 | 86 | 20,667 | 53.9% | no |
| `cap-60` | 131 | 1 | 108 | 15,951 | 41.6% | no |

**The run counts.** valid.py passed before the verdict was read: `cap-133` and `push-19.95` ran live on the first 12 questions and matched the offline reading 12 of 12 each, and all 240 stock thoughts read again at full length gave stock's choice. No push would have skipped a thought, so all eight settings stayed in the comparison.

**The rule.**

- Close to stock: 1 gained, 3 lost, a net loss of 2 where 5 is allowed.
- Fewer steps than stock: the middle 95% of 10,000 draws of the 40 question types puts the gap at −37.2 to −20.9 steps a question.
- Fewer steps than the best simple setting, `push-19.95`: −34.5 to −17.7 steps a question. Against it rank 4 also gained 1 and lost 3.

**Beside the rule.** The settings no other beats on both right answers and steps are rank 4, `push-19.95` and the caps from 133 down. The cheapest simple setting with at least rank 4's 236 right is `push-19.95`, at 6,255 more steps. This does not change the picture.

**Where the changes fall.** All three of rank 4's losses are in one question type, trays of bread rolls (`b05`), the type that held four of rank 4's seven wrong answers on the [first 240](../RESULT.md). Its one gain is a loading-order question stock got wrong. The two chose the same option on 236 of 240. Rank 4 took fewer steps on 187 questions and more on 51.

**Cost, measured.** Twelve at a time, a question took 20.61 s with rank 4 and 24.21 s with stock, 14.9% less. One at a time it took 56.57 s against 76.76 s, 26.3% less. Installing took 0.172 s a batch on average and removing it 0.022 s. The rivals' seconds were not run: from its steps, `push-19.95` would take about 23.77 s a question in batches, so the switch of 0.194 s pays for itself within the first question. Peak memory was 28.0 GB with rank 4 and 25.7 GB with stock, mostly the installer's second dense copy of 96 matrices (1.81 GB).

**Undo worked.** After every batch each matrix was the same object as before the adapter went in. At the end a hash over the bytes of all 96 matrices matched the one taken at the start.

**Limits.** This is development evidence. The builder drew these questions from the same 40 question makers as the first screen. Ordinary code answers every question, and stock already gets 238 right, so accuracy can only show damage and the run cannot show that the saving is useful work. The separately written set the first plan promised is still owed before any claim about a replacement. No ablation or fitting has run.

**Next, as the plan says.** The [60 nearby questions](../../char/neighbors.py), at once and after a thought. Then remove and restore rank 4's matrices by type and by block range, to find whether some part carries the saving alone. A reversible function is fitted only if one does.
