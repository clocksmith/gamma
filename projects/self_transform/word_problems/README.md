# G1 on word problems: do Inkling's states find wrong answers that a strong rival misses?

*North star:* [G1](../README.md#g1-self-awareness), catch more wrong answers at the same review budget.
*Room above the rival:* unknown. The preparation measures it, and the run doesn't start without it.

**Locked on 2026-12-31. No model has read these questions for it yet.** An independent reviewer checked plan and programs before the lock and changed the design: one fit, frozen, judged once.

**Why another G1 test.** [Our audit](../error_signals/AUDIT.doc.jsonl#what-reopens-g1) stopped G1 tests until there's a costed design that can resolve small gains. This is one: 3,792 answers are judged, and a useful lead is more than one extra wrong answer per 50 reviews. At a true lead of about two, 56 to 92% of simulated runs passed against one rival. The test starts only if 400 questions project an hour or less for the rest. That needs a much faster reader for Inkling. We have a candidate, but neither its speed nor its exactness has been shown on the chip yet.

## What is asked

Inkling reads a short word problem and writes only the number, without steps. We review a quarter of the answers. Does a fit that also sees Inkling's internal states put more wrong answers into that quarter than the same fit without them?

- **Why this work.** The questions are short, and the keys are whole numbers. So we can afford thousands of answers if the new reader is fast enough, and with that many the test can also show that there's nothing useful to find.
- **What we don't rely on.** [One study](https://arxiv.org/abs/2410.02707) reports a large lead for states on such problems. [Its code](https://github.com/technion-cs-nlp/LLMsKnow/blob/main/src/extract_exact_answer.py) uses the answer key to find the token that it measures.

## Questions

[GSM8K](https://github.com/openai/grade-school-math) at commit `3101c7d5`, MIT licence, 8,792 questions. Counted from the question text alone: no exact copies, and 158 share 30% or more of their three-word phrases with another one, in groups of at most three. A fixed hash divides whole groups. Every group with one of the official 1,319 test questions goes to the judging part.

| Part | Questions | Use |
| --- | ---: | --- |
| Preparation | 400 | Fixes the prompt, the parser, the price and the share of wrong answers. Afterwards nothing changes. |
| Fitting | 5,000 | The 400, read again, and 4,600 others. Every choice is made here, by four inner folds: the strength of each fit, the layer, and whether a block of evidence joins at all. |
| Judging | 3,792 | Marked once, after all fits are saved and their hash is written down. |

**The program keeps the order.** [run.py](run.py) first puts the questions, the keys of the fitting side and the keys of the judging side into three files, and writes down their hashes. The judging questions go to the reader only after the fits are frozen, and only if the states joined. The judging keys are opened once, after the scores of all judging answers are saved. Each step checks the hashes of the files that it depends on, and stops if one has changed. [score.py](score.py) fits and judges. [test_run.py](test_run.py), [test_score.py](test_score.py) and [test_late.py](test_late.py) check the programs on made-up data; tested with numpy 2.6.0 and tokenizers 0.23.3.

**What is already fixed.** [seal.json](seal.json) holds the hashes of the questions, of both key files, of the split and of [the prompt](prompt.json). The full split stays private until the result, to make tuning on the judging part harder. Part of it is known: the 1,319 official test questions are all judged.

**Late questions.** A reader can start well and drift over thousands of questions. So before each long start we pick three whole batches of four questions: the first, the middle and the last one. Afterwards a fresh start with the same settings reads them again, in the order last, middle, first. If the run ends with a shorter batch, that one follows. [late.py](late.py) demands the same answers and the same samples. For each written token, log-probability, margin and entropy may each differ by at most .01, and by at most .001 in the median. The log-probabilities of Yes and of No may differ by at most .01, their log-odds by at most .02. The states must stay within the limits for the new reader. Without a pass for exactly these answers, run.py makes no decision after the 400, fits nothing and opens no judging key. This rule was added on 2026-12-31, after the lock and before any model had read a question for this test.

The inner folds share scales and word weights that come from all fitting questions, without any marks.

**An early stop.** If the inner folds don't take the states in, both fits are the same and the lead is exactly 0. Then the judging part stays closed, for a better idea.

**Why not five folds that take turns?** Their fits share questions, so their results depend on each other, and bounds that ignore this can be wrong. With one frozen fit, the bounds hold for exactly the fit that would be used.

## The answer

- Greedy, thought closed, at most 12 tokens. The prompt shows examples that we made up ourselves.
- One parser, blind to the key: the whole answer must be one number. A currency sign before it, separators inside it and one full stop after it are allowed. The answer must end by itself within the 12 tokens.
- Anything else is invalid. It counts as wrong and stands first on every list, in the same order. So invalid answers use up reviews for everybody alike. We also report the result for valid answers alone.
- States are taken in the same reading at two places: the end of the question, just before Inkling writes, and the last token of the number. At each place there are four of them: the ends of pass 1, 2 and 3, and the final one. A fit may take one of these eight. The parser finds the token, never the key.

## Who competes

| Name | What the fit sees |
| --- | --- |
| O | log-probability, margin and entropy of each written token at its place, their sums and extremes, the odds of a yes/no question about the answer, how many of eight sampled answers give the same number and how the others spread, lengths |
| O+T | O, and the words and numbers of the question, each digit of the answer at its place, its size against the numbers in the question, and whether one or two steps of arithmetic on them give it |
| O+H | O and the states |
| O+T+H | everything |

All four use the same kind of fit, the same inner folds, the same number of reviews and the same blind order for ties. The rival O+T gets more chances to improve in the search than the states do.

**A pass must hold against each of these rivals:** O+T, O, O+T without the yes/no question and the samples, and the raw log-probability of the answer, ranked without any fit. "No useful gain" is decided against O+T alone.

The yes/no question and the samples cost extra reading, for all four fits alike. What happens if they're too expensive is fixed below.

*A more expensive reference, on the 400 only:* a second answer with written steps, and what its disagreement catches. It is reported with its price.

## The rule, fixed before any result

The lead is the number of extra wrong answers found, divided by the number of reviews. Useful means **more than one extra per 50 reviews (.02)**.

- **Pass:** the lower one-sided 95% bound is above .02.
- **No useful gain from this fit:** the upper one-sided 95% bound is below .02.
- **Open:** anything else. We say so, and we don't add questions afterwards.

The bounds come from resampling whole groups of questions and ranking again each time, for both sides together. We also report the wrong answers missed and the right ones reviewed, for each side.

**How often this rule decides,** simulated with made-up scores for 3,790 answers and one rival, 2,000 times per case, with 1,000 resamples each. There are three kinds of data and two degrees of likeness between the scores ([margin.py](margin.py), [results](margin.jsonl)):

| True lead per 50 reviews | Outcome | Scores very alike | Less alike |
| ---: | --- | ---: | ---: |
| 0 | no useful gain | 99 to 100% | 57 to 64% |
| just above 1 | pass | 2 to 3% | 5% |
| just above 1 | no useful gain | 1 to 2% | 3 to 4% |
| 2 | pass | 87 to 92% | 56 to 65% |
| 3 | pass | 100% | 97 to 98% |

Each range covers the three kinds of data. "Just above 1" means a true lead of .0201 to .0209, as the reviewer calculated, so close to the margin that both answers should be rare. The largest share of panels in which a bound missed the truth was 5.6%, against 5% intended. That's an observation, not a guarantee.

The rule must hold against four rivals at once, so a real pass is less likely than the table says.

## After the 400: what decides, fixed beforehand

`run.py room` applies these rules in this order and writes the answer down. It doesn't look at the states.

**First the price.** It's calculated for all 8,792 questions in the two starts that remain. The measured time on the wall, without loading and opening, is scaled up; loading and opening are added once per start. The second reading of a few late questions is reported separately.

1. Up to 60 minutes with everything: everything stays.
2. Otherwise the eight samples go, for all fits, if that brings it to 60 minutes or less. The yes/no question stays.
3. Otherwise no start, and a new plan. The 3,792 judging questions are never cut.

**Then the room above the rival,** measured with exactly what the rival will have in the run. If the samples go, they count for nothing here either.

**No start if**

- the new reader misses the limits for parity in the setting that we'd use. Both read the same tokens, and our old, exact reader is the reference. The absolute difference in a written token's log-probability may be at most .001 nat in the median and .01 at the 99th percentile. At every position the total variation may be at most .01. For the states we take each token's largest absolute difference in any coordinate, where both readers chose the same experts: below .001 in the median, .01 at the 99th percentile and .05 at most. No change of the winning token may stay unexplained;
- fewer than 15% or more than 60% of the 400 answers are wrong;
- more than 5% can't be parsed. Then one correction of the prompt is allowed (`run.py correct`), and the same 400 are read once more. After a second miss we stop;
- O+T already fills 95% of its 100 reviews with wrong answers. This is counted with four fits, each blind to the answers that it ranks. Fits that rank their own questions look better than they are: in the reviewer's made-up example 100 of 100 instead of 85.

**What the decision binds:** the hashes of the 400 answers and of their times, and the exact prompt file for the run. That file is the approved prompt, or the same one with 0 samples instead of 8. If anything differs, `run.py fit` refuses to work.

## What a result wouldn't show

- One model, one kind of question, answers without steps, a linear fit on the states. "No useful gain" doesn't cover other layers, fits or tasks.
- **A pass wouldn't meet G1 yet.** These questions have been public since 2021, so Inkling may have seen them in training. G1 asks for fresh requests. The next step would be the same frozen fit on questions that were never public.
- The rivals are the ones named above. States can still carry something that the visible text would also give to a better rival.
