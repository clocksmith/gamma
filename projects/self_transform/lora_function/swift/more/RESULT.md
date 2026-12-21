# Swift rank 4 saves thinking that none of eight simple settings saves

**Rank 4 goes on.** On 240 fresh questions it took 18.1% fewer decode steps than stock and lost two answers net. The best of the eight simple settings kept every answer and saved 1.8%. The cap matched to rank 4's steps lost 18 answers. All three conditions of the [plan](PLAN.md) hold.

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

**Rivals not run.** Thinking level 0.1; a push above 20, since [tune.py](tune.py) tried pushes up to 20 only; and the shorter prompt "Think in under 30 words.", which on the first 240 got 236 right at 92.2% of stock's steps. So "no simple setting" covers these eight only.

**Where the changes fall.** All three of rank 4's losses are in one question type, trays of bread rolls (`b05`), the type that held four of rank 4's seven wrong answers on the [first 240](../RESULT.md). On all four seated meals here rank 4 baked one tray more than the answer, as if the buffet's extra tray applied; stock got three of the four. Both got both buffets right. A reviewer recounted the first draw too: over both, rank 4 got 0 of 8 seated meals and stock 6 of 8, and both got all four buffets. So the loss is one rule's exception applied where it does not hold, and fresh cases should probe such exceptions. Its one gain is a loading-order question stock got wrong. The two chose the same option on 236 of 240. Rank 4 took fewer steps on 187 questions and more on 51.

**Cost, measured.** Twelve at a time, a question took 20.61 s with rank 4 and 24.21 s with stock, 14.9% less. One at a time, on 12 questions, it took 56.57 s against 76.76 s, 26.3% less. On those 12 it took 27.9% fewer steps (1,271 against 1,762) at about the same time a step, so this is the step drop on 12 questions, not a general speedup of single requests. Installing took 0.172 s a batch on average and removing it 0.022 s. The rivals' seconds were not run: from its steps, `push-19.95` would take about 23.77 s a question in batches, so the switch of 0.194 s pays for itself within the first question. Peak memory was 28.0 GB with rank 4 and 25.7 GB with stock, mostly the installer's second dense copy of 96 matrices (1.81 GB).

**Undo worked.** After every batch each matrix was the same object as before the adapter went in. At the end a hash over the bytes of all 96 matrices matched the one taken at the start.

**Limits.** This is development evidence. The builder drew these questions from the same 40 question makers as the first screen. Ordinary code answers every question, and stock already gets 238 right, so accuracy can only show damage and the run cannot show that the saving is useful work. The separately written set the first plan promised is still owed before any claim about a replacement. No ablation or fitting has run.

## Nearby questions: no damage

**Rank 4 leaves the 60 nearby questions alone.** It lost 2 and gained 11 against stock at once, and matched stock on all 60 after a thought, where the [frozen rule](NEAR.md) allows 3 net losses in each arm. [near_valid.py](near_valid.py) passed before grading: every input, row and pass check matched #7's stock run.

[Locked answers](OUTPUTS.sha256), pushed before grading · [Grades](evidence/grade-near1.json)

| 60 nearby questions | Stock | Rank 4 | Gained | Lost |
| --- | ---: | ---: | ---: | ---: |
| At once | 28 | 37 | 11 | 2 |
| After a thought | 60 | 60 | 0 | 0 |
| Decode steps after a thought | 5,751 | 4,967 | | |
| Thought tokens | 4,973 | 4,189 | | |

- **At once, the gains are mostly format.** Stock wraps 30 replies in a one-key object where a JSON string was asked for, and rank 4 wraps 12. Its gains are 8 facts and 3 copies. Its two losses are code results with the wrong value: 55 for 60 and 9 for 18.
- **After a thought the saving carries over.** Rank 4 took 86.4% of stock's decode steps, 13.6% fewer, with every answer right. Here stock is at the ceiling too, so this shows the saving without loss, not a gain. Serving time does not follow: rank 4 took 743 s against stock's 701 s after a thought, and 250 s against 235 s at once. The two ran in separate processes beside different jobs on the same machine, so these seconds are not a fair comparison and no time saving is claimed here.

**Next.** Rank 4 is not taken apart or fitted on these job questions next. A reviewer pointed out on 2026-12-20 that the [follow-up decision](../RESULT.md#follow-up-decision) asks for fresh, separately authored requests, and these were drawn by the builder. Localizing waits for a usefulness check on separately authored questions where stock is not at the ceiling, with level 0.1, pushes above 20 and the shorter prompt among the rivals.
