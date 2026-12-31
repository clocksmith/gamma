# Regime audit after four G1 misses: no qualifying gain from Inkling's internal signals

North-star link: [G1](../README.md#g1-self-awareness) wants internal signals that catch more wrong answers than ordinary confidence. Four tests in a row found no qualifying gain.
Headroom check: a perfect list would find 22 more wrong answers in the last test, 84 more in the third, and at most 28 and 59 more in the first two. Our best internal score gained one, on the SQL queries.

**No further G1 test is justified at this cost. G1 stays open.** We stop testing internal signals on answers that Inkling works out from its prompt at once, or from a thought cut short. Two other ideas were weighed on 2026-12-27, and neither runs: [facts from memory](#facts-from-memory-untested) stay untested, because an hour would most likely miss the gain that we expect. [Superseded values in real code](#superseded-values-in-real-code-stopped-on-supply) stopped on supply. Neither idea is refuted.

## What the four share

| Test | Its internal scores were fitted to find | Wrong, of all | Reviews | By chance | Best ordinary | Best with the inside | Most possible |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Yes or no](../readouts/RESULT.md) | helpful calls. Errors found are secondary | 78 of 240 | 60 | 19.5 | **32** | 25 | at most 60 |
| [Yes or no, new jobs](../coda_skip/RESULT.md) | helpful calls. Errors found are secondary | 112 of 480 | 120 | 28 | **53** | 18 | at most 112 |
| [SQL queries](RESULT.md) | errors | 349 of 1,217 | 304 | 87.2, or 136.1 | 220 | **221** | 304 |
| [Thoughts closed at 100 tokens](../closed_thoughts/RESULT.md) | errors | 62 of 240 | 60 | 15.5 | **38** | 34 | 60 |

- **The first two rows say little about the signals as error finders.** The scores shown there were trained to pick calls to a helper that would pay. Both tests also allowed only five reviews a batch of 20, so the most possible may be lower than the table says.
- **SQL has two chance figures.** Drawing 304 blindly finds 87.2. Every score there puts the 85 queries first that fail or return nothing, and drawing the rest blindly finds 136.1.
- **The signals.** All four read what the earlier passes would have said. The last two also read how close the choice of experts was, and the third a probe on the states. In the fourth, its three signals alone found 13, fewer than chance.
- **The ground.** The facts needed for the answer stood in the prompt, and it was given at once or after a thought that was cut short. Why each answer was wrong, we haven't measured.
- **Earlier passes told less when read alone.** On [960 saved choices](evidence/saved_states.txt) a probe has an AUC of .595 after pass 1, .724 after pass 2 and .872 after pass 3. The plain margin has .888. On [480 others](evidence/saved_choices.txt) adding the passes changed 84 found into 83. That doesn't show that earlier states carry nothing different. It shows that our ways of reading them added nothing that we could measure there. A preregistered development screen of single-scalar recurrent-pass residual motion on the same 960 saved choices also failed to beat raw margin (93 vs 97 at 240 reviews; [MOTION-RESULT.md](MOTION-RESULT.md)).
- **The rival.** It grew from one number to eleven, the best picked with the marks in hand. That is fair to the goal and hard on small gains. On SQL the ordinary fit found 27 more than the log-probability of the whole query, and the fit with the inside led that ordinary fit by one. On the closed thoughts the ordinary fit found 34 with and without the inside, and margin alone 38. So there a stronger rival isn't the reason for the miss.
- **Few marked answers for the probes.** They learned from about 1,200 marked answers at most. Published probes learned from 1,500 to 10,000. So a poor reading of the states is not ruled out.

## Where there is room

**A perfect list would add at most 28 and 59 wrong answers to the best ordinary one in the first two tests, 84 in the third and 22 in the fourth. That is a ceiling and no forecast.** Margin alone had an AUC of .88 in the fourth test. What confidence leaves are wrong answers that look no more doubtful than many right ones. An internal signal has to tell those two apart, and none of ours did so well enough.

Two other things have found more, and neither is an internal signal:

- **Several ordinary signals fitted together,** with the words of the question and each database's record: 220 of the SQL queries, where the best single number found 193.
- **Finishing the thought.** In the fourth test's questions that leaves 2 wrong of 240.

## Facts from memory: untested

**This was the first idea: short public trivia questions.** Here the prompt doesn't hold the facts, so the answer has to come from the weights. I found no page here that asked such questions.

**What others report,** as AUC:

| Study, and where the numbers stand | Probe on the states | Reported comparator | Question text alone |
| --- | ---: | --- | ---: |
| [Trivia questions, two models of 7B and 8B](https://arxiv.org/abs/2410.02707), table 1 | .85, .83 | .75, .79: lowest logit of the exact answer | not given |
| [Four question sets, one 8B model](https://arxiv.org/abs/2509.15339), tables 1 and 3 | .77 to .89 | .49 to .75: plain confidence. The better of that and confidence after a one-word prompt, set by set: .63 to .78 | .67 to .70 on three of the sets, .83 on the fourth |
| [Medical questions, four small models](https://arxiv.org/abs/2609.01361), partly read in summary | ahead by .05 and .04 on two models, level on the other two | asking the model itself | not given |

**The second study also refined its sets, and the leads shrink.** "Type" means that binary questions were taken out: comparisons in HotpotQA, and Boolean and numerical questions in Mintaka. That holds no type out of the training. "Domain" means that the domains of the test don't overlap with those of the training. Confidence here is the one after a one-word prompt. All numbers are from its table 3, for the 8B model.

| Set | Refined by | Confidence alone | Probe alone | **Confidence and probe** | The two together, against confidence alone |
| --- | --- | ---: | ---: | ---: | ---: |
| ParaRel | domain | .731 | .703 | **.761** | +.030 |
| Mintaka | type and domain | .755 | .728 | **.749** | -.006 |
| HotpotQA | type | .738 | .732 | **.755** | +.017 |
| Explain, long answers | domain | .623 | .686 | **.700** | +.078 |

**The last column is the comparison that G1 asks for.** The probe alone trails on three sets. Added to confidence, it leads on three. Before the refinement the two together led on all four, by .057 to .225.

**Three reasons to expect less from ours:**

1. The rivals there are mostly single numbers. Ours is a fit of all of them with the question's words, and the question's words alone do well.
2. Their probes learned from thousands of marked answers. Ours would learn from about 350.
3. The first study sees leads on other work too, such as mathematics. None of our tests gave a qualifying one. So published leads haven't carried over to Inkling so far.

**What I expect, as a judgement:** a small gain, between nothing and .03 in AUC, when a probe is added to our stronger ordinary fit and whole domains are held out. The three short-answer sets above gave -.006 to +.030 against one confidence number, with far more marked answers. A lead isn't ruled out, and neither is a loss.

### Why it isn't run

**The hour would see only a gain about twice as large as the most we expect.** The screen would have asked 400 trivia questions in eight subjects, at once, for about an hour of processor. The same ordinary numbers stand on both sides, whole subjects are held out, and 100 answers are reviewed. It opens if the probe adds at least 6 catches over the best ordinary ranking, and still leads without any one subject. It needs 80 wrong answers and room for 15 more catches, or it settles nothing.

[Simulated](fact_power.py) with made-up scores, 25 to 45% wrong and an ordinary AUC of .72 or .80 ([every row](fact_power.txt)):

| True gain in AUC | The screen opens |
| ---: | ---: |
| none | 1 to 5% |
| .02 | 6 to 19% |
| .04 | 27 to 45% |
| .08 | 76 to 98% |

- **None of the published numbers estimates what G1 needs:** extra catches at a fixed number of reviews, over a fit of all ordinary numbers.
- **The simulation makes no fit,** and its answers are independent within a subject. A real screen would see less.
- **A pass on fresh trivia could have supported G1 for such questions.** So this is a decision about cost and says nothing against the idea.
- **2026-12-29 multi-budget check (`STOP`):** [facts_fit.py](facts_fit.py) ([output](evidence/facts_fit.txt)) and [NOT_RUN.md](../NOT_RUN.md#g1-facts-from-memory) extend this check to four review shares (10, 20, 30 and 40%) with a fitted probe and PCA variance selection; spending stays stopped because nobody has measured how much of Inkling's error signal the kept directions hold. Two scenarios: all of it (68.3% and 92.1% pass at 1,600 and 3,200 confirmation answers; 8.53 and 12.37 processor hours, or 11.43 without the pilot), or 1.64% of it (1.05% and 0.95% pass).

## Superseded values in real code: stopped on supply

**This was the reviewer's idea.** Inkling reads code in which a later write replaces an earlier value, and may stay confident of the old one. The reviewer fixed a floor before anything was counted: 180 different families of code.

**The host counted a public set, without a model:** [CodeSense](https://arxiv.org/abs/2506.00750), tasks on the code of real projects, under CC BY 4.0. Its Python files hold

| Tasks | In all | With one signed integer as the answer |
| --- | ---: | --- |
| On functions | 308 | 21 |
| On blocks | 1,861, from 971 functions | 217, from 151 functions |

That is at most 172 different bodies, under the floor before any finer filter. No other set is searched.

## The owner's public suite

**It stays unspent.** The owner authorized "a verified public multi-hundred-task coding/bug-fix suite". Two files of a public set were fetched for the count above, and they aren't committed. No suite is used for internal signals now: predicting what a program prints, or choosing between proposals, is again work from facts in the prompt. There four tests gave no qualifying gain.

**Code that Inkling writes was weighed later the same day, and it doesn't run either.** A finished thought followed by whole code, marked by hidden checks of what the code does, would be a new kind of work for G1. Two things stop it before any model runs:

- **Nothing here can run such code safely.** Each reply would need a disposable machine without network, host files or credentials. We don't build one for a pilot. *Added 2026-12-29:* Jupiter has `bwrap`, and a trial sandbox there had no network and no home folder. So this reason may no longer hold. No generated code has been run in it.
- **A confirmation would cost too much.** Take independent groups of four answers, in which each method flags one. Suppose only the new method catches an error in 25% of the groups, and only the fixed rival in 5%. That averages 10 more catches for every 50 reviews. With 200 answers, a one-sided exact sign test at .05 detects the lead about 81% of the time. At 20% against 10% it takes 796 answers for about 80%. At the caps, 200 answers cost 5.4 hours of the processor before loading, replay and marking.

[MBPP](https://github.com/google-research/google-research/tree/master/mbpp), a public set of 974 small Python tasks, would be the first to count. Nothing was fetched for this.

## A claim against its negation: stopped on saved scores

**2026-12-29. Asking Inkling whether its query is right [beat the entropy of the last token by 54 found errors and didn't beat the log-probability of the whole query](YES-NO-RESULT.md).** Adding the two gave no consistent advantage either. The answers were the saved ones of the SQL test, so this is exploratory. Written diagnoses weren't tested.

## What reopens G1

One of these:

- a costed design that can resolve gains as small as these, or
- marked answers with saved states that already exist, so that a screen is cheap.

For [the PCA design of 2026-12-29](../NOT_RUN.md#g1-facts-from-memory), independent evidence about how much error signal survives projection would inform that estimate.

## What counts as G1

**A fit of ordinary signals is a rival under G1, not a way to meet it.** This is the host's reading of the goal's sentence together with its hypothesis, and the reviewer agrees. The owner hasn't ruled on it. So the 27 that the ordinary fit gained on the SQL queries don't count for G1, and the 1,216 fresh SQL questions stay closed.
