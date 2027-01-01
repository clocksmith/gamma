# G1 on word problems: do Inkling's states find wrong answers that a strong rival misses?

*North star:* [G1](../README.md#g1-self-awareness), catch more wrong answers at the same review budget.
*Room above the rival:* unknown. The preparation measures it, and the run doesn't start without it.

**Locked on 2026-12-31. No model has read these questions for it yet.** An independent reviewer checked plan and programs before the lock and changed the design: one fit, frozen, judged once.

**Stopped on 2027-01-01, before any model read the 400.** The candidate reader, whose build is pinned in the seal, can't start this test. On the chip it missed the plan's parity limits against the CPU reference, which by the plan means no start. And by the plan's own price formula, its measured practice times already exceed the room's 60-minute limit.
- *Exactness.* On the chip it read the first practice group again bit for bit, but it didn't match the CPU reference within the plan's frozen limits. The written answers, the logits, the yes/no answers and the stored states all failed. The comparison report is `1f4b45503562cc699d7a7082b7a6f6629ce9bb16faf3b3e63ba562b6b70d48a7`.
- *Price.* By the plan's own formula (`price` in [run.py](run.py), `0570c3bfb2efd3ee44066f9cfcd1e2d8897e792c73ae3dededd24ceff47151ab`), the reader's measured practice times exceed the room's 60-minute limit, with the samples and without them. The practice timings are bound by the hash under *One group size* below.

So the 400, the fitting and judging parts and all their keys stay unread, the seal is untouched, and no room decision was written. The seal names this reader's build, so another reader means a new plan, as the plan itself says.

**Afterwards, a diagnosis on the first practice group only.** It asked whether the exactness gap comes from storing K and V as float16 inside flash attention. A patched build of the same reader kept them as float32, reading a widened copy of the same model. It isn't the build in the seal, and nothing here is a plan number. The run checked the chip's kernel log live, one try, and ended without a stop.
- *Verdict,* the pinned check's words: "most - keeping K and V as F32 in Flash Attention removes most of the remaining gap at layer 17, but something else still keeps the reader outside the frozen limits on practice group 1 (diagnosis only)". The verdict file is `a6108603fccfbf5c08bccc901861deff5a003cc3d5dd90a4d4d6c4166c8ffbcc`.
- *Why it still fails.* No logit or yes/no measure exceeded its limit. The check fails for two other reasons, both in the comparison report `0f534a3443785097f0c7fa5011f6d5e2b02e54bc07d38d416bed8f1ebebe1110`:
  - At 2 of the 16 questions, the reference's written path came from an earlier chip reading (run1), so those two can't be compared. The same build without float32 K and V wrote the same 16 answers, so this is not an effect of the change.
  - At the median token, the largest difference in the stored states is one float16 step of the dump, above that limit.
- The limits stay as frozen, and the price finding above is unchanged.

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

**The program keeps the order.** [run.py](run.py) first puts the questions, the keys of the fitting side and the keys of the judging side into three files, and writes down their hashes. The judging questions go to the reader only after the fits are frozen, and only if the states joined. The judging keys are opened once, after the scores of all judging answers are saved. Each step checks the hashes of the files that it depends on, and stops if one has changed. [score.py](score.py) fits and judges. [groups.py](groups.py) compares two groupings of the same questions. [test_run.py](test_run.py), [test_score.py](test_score.py), [test_late.py](test_late.py) and [test_groups.py](test_groups.py) check the programs on made-up data; tested with numpy 2.6.0 and tokenizers 0.23.3.

**What is already fixed.** [seal.json](seal.json) holds the hashes of the questions, of both key files, of the split and of [the prompt](prompt.json). The full split stays private until the result, to make tuning on the judging part harder. Part of it is known: the 1,319 official test questions are all judged.

**Late questions.** A reader can start well and drift over thousands of questions. So before each long start we pick three whole groups (see below): the first, the middle and the last one. Afterwards a fresh start with the same settings reads them again, in the order last, middle, first. If the start ends with a short group, that one follows. [late.py](late.py) demands the same answers and the same samples. For each written token, log-probability, margin and entropy may each differ by at most .01, and by at most .001 in the median. The log-probabilities of Yes and of No may differ by at most .01, their log-odds by at most .02. The states must stay within the limits for the new reader. Without a pass for exactly these answers, run.py makes no decision after the 400, fits nothing and opens no judging key. This rule was added on 2026-12-31, after the lock and before any model had read a question for this test.

The inner folds share scales and word weights that come from all fitting questions, without any marks.

**An early stop.** If the inner folds don't take the states in, both fits are the same and the lead is exactly 0. Then the judging part stays closed, for a better idea.

**Why not five folds that take turns?** Their fits share questions, so their results depend on each other, and bounds that ignore this can be wrong. With one frozen fit, the bounds hold for exactly the fit that would be used.

## Groups of questions

*Added on 2027-01-01, before any model had read a question for this test.*

The fast reader reads G questions at once, each in its own sequence. An independent reviewer named five places where grouping could shift the result. Each is fixed here, and [run.py](run.py) enforces it.

**One group size, measured outside the test.** G is **16**. It was fixed by timing 48 practice questions that we wrote ourselves, in exactly the setting of the run: answer, yes/no question, eight samples. The practice questions are longer than the 400 (80 against 64 tokens on average), so the measured time errs on the high side. The rule was fixed before the measurement:
- The time per question is the reader's own time from its timing files, summed over the groups and divided by 48, without loading the model.
- The chip reads the 48 four times, in the order 16, 24, 24, 16.
- G is 24 only if it passes the capacity check, the chip has passed a step with 192 output rows (the sampling step of a group of 24), and 24 is at least 10% faster than 16 in both pairs. Otherwise G is 16, and if the 192-row step wasn't reached, only the first reading is made.

*Measured on 2027-01-01, before any model had read the 400.*
- G is 16 by this rule: 24 was not at least 10% faster than 16 in both practice pairs. The staircase passed every step up to 256, and the 192-row step passed.
- The raw folder of the four practice readings is bound by the hash of its list, `25b2185d04b7b1fb0b63ae0f65fa37b0bc984d6f66178e58b575244cad4cef78`.
- The rule's output is bound by `bf4fe5af4cad865db3a3baaa619f52563f2761ce158dad42157c3685ce0d2bd6`.
- The folder also holds two older timing files from an earlier session. A reviewer checked that every reading of this session, and every file the rule reads, carries the reader's hash.

**At most `max_safe_ubatch` tokens per step everywhere.** That's the largest step the chip's staircase passed, at most 256. A joint reading of 24 questions, about 1,900 tokens, is split into such steps. groups.json holds G, the step limit, the hash of the reader build, its environment variables and the hashes of the raw practice timings. Its own hash is in [seal.json](seal.json), written before any model read the 400.

The file stays off this repository, because one of its variables is a local path. Its values:
- G 16, step 256, reader build `0d3d08763bf275d8db1aed90badc0bca1035307d0fcf9fa3d9701d63ea9223e4`;
- `GGML_VK_DISABLE_INTEGER_DOT_PRODUCT=1`, `GGML_VK_MAX_NODES_PER_SUBMIT=10`, `GGML_VK_SERIALIZE_SUBMISSIONS=1`.

**How the groups are formed.** The same rule for every part, every start and every second reading:
1. If a part doesn't divide by G, the n mod G questions whose IDs hash lowest form one short group, read last. So a short group is never the longest or the shortest questions.
2. The others are sorted by their number of tokens, ties broken by hash, and cut into groups of G. Questions of similar length waste less work.
3. The groups are read in random order: a hash of each group's first ID, with the seed 20261231 published above. Only within a group are the questions sorted.

**A stop ends the start.** A start that doesn't finish its last group, for whatever reason, isn't used: nothing from it is fitted, judged or priced. It is repeated whole, from the first group, with the same input file. The hour in the price rule is a projection from the 400; no run is stopped at a time limit.

**The same reading for everything.** The 400, the fitting and judging parts and the second readings of late groups all use the same G, the same rule, the same reader build and the same environment variables. A question's answer, its states, its yes/no question and its eight samples come from the same group. Each sample's seed depends only on the question's ID and the sample's number, so regrouping changes what is drawn only through rounding.

**No question sees another.** Each question has its own sequence. The shared opening is copied into it at positions from 0, and the question follows where the opening ends, exactly as if it were read alone. The CPU reference of the parity check reads each question alone, one at a time. So a leak between neighbours would fail the parity limits instead of passing as rounding.

**A second grouping with random neighbours.** After the chip has read the 400 in the run's groups (reading S), it reads them once more in groups of G formed from a hash of the ID alone, with the same seed (reading R). Both use the same reader build and environment variables. In the 400 a question keeps 0.69 of its 15 neighbours on average at 16, and 1.4 of 23 at 24; none keeps more than 4. The rule demands that none keeps half. At 24 the 400 end with a short group of 16, with lengths from 33 to 101 tokens. Then, without any key, the two readings are compared for each side of the test, so that a difference on one side can't be averaged away by the other:

- *what the rival O+T sees:* answers, the values of each written token, the yes/no odds, the eight sample answers;
- *what the states add:* the states at the eight places.

*Changed on 2027-01-01, before any model had read a question for this test: checking both readings in full against the CPU reference wasn't priced. The reference reads each question alone, in about 95 seconds, so S and R would have taken about 21 hours. The three checks below take about 65 to 80 minutes of the processor.*

Limits, fixed now:
- S is checked against the CPU reference in three ways, with the parity limits below:
  1. *The practice group.* The first group of the first practice reading of size G is read again, with its logits written. The reference reads the same questions, and the limits must hold for every one of them.
  2. *A fixed sample of the 400.* It depends only on the IDs and the lengths, so it's fixed before any reading. It holds the 16 questions with the lowest hash of `parity:` and the ID, the shortest and the longest question, and at 24 two more from the short group, by the same hash. S's input is read once more, with its logits written (reading D). The reference reads the sample and every answer that differs between S and R, as D wrote them. The limits must hold for all of them.
  3. *Bit for bit.* Writing the logits must change nothing: D must equal S bit for bit, and practice group 1 read again must equal the practice reading. The two practice readings of size G must be bit-identical too; if they aren't, none of the 400 is read before a new review. Below 192 rows there's only one practice reading, and group 1 read again must still be bit-identical.
- Between S and R, at most 4 of the 400 answers differ. Where each difference begins, the reference, reading S's text, must have S's token and R's token as its winner and its runner-up, less than .01 nat apart in its raw logits. At most 2% of the 3,200 sample answers differ. A sample answer differs if any of its tokens differs. Both readings draw with the same seed and the same sampler, which inverts the distribution at a uniform draw. So a difference is a change in the distribution, not a different random stream.
- Between S and R, token values and states stay within the parity limits, too.

If any limit is missed, the grouped reader isn't used for this test: no start, and a new plan. [groups.py](groups.py) compares the readings before `run.py room` opens a key, and room refuses to work without a pass for exactly these answers. The parity results must name the hash of the answers they checked and show the plan's limits. The sample can't show that the limits hold for all 400. What it adds to the practice group is the setting of the 400: their lengths, their groups and the short group.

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
