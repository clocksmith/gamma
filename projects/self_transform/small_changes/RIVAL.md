North-star link: [G1](../README.md#g1-self-awareness) needs work where a thought clearly helps and still leaves many wrong answers. If a cheaper way helps as much, it isn't the thought that helps.
Headroom check: [with a thought](RESULT.md) 4 of ten real code changes passed their tests, 2 were silent misses and 4 are unknown. At once none was confirmed right, and 6 replies held the old function.

# Plan: does telling Inkling that the function has to change do as much as a thought?

**Stock Inkling makes the same ten changes at once again, with one more sentence, and a second ask where the old function comes back. The thought leads if it has at least 2 more right than this rival, however the unknown replies turn out.** No reply of the rival exists yet. The rule below is fixed before one does.

*Added after both runs:* [the result](RIVAL-RESULT.md). The rival got none confirmed right, so the thought leads.

## The rival

1. **First ask:** the request of [the frozen ten](FROZEN.md), word for word, with this at its end:

   > The function `NAME` has to change, and your reply is checked against the old version.

2. **[A program](rival.py) takes the one function out of the reply,** whatever stands around it, and says whether it is still the old one: the same but for spaces, comments and kinds of quotes. It runs no test. If the reply holds no such function, or more than one, that is an open miss.
3. **Second ask, only where a reply that wasn't cut is still the old function:** the first ask, word for word, with this after it:

   > You were asked this before, and `NAME` came back unchanged.

   It doesn't show the first reply. What comes back is final.

Every ask gets one greedy reply with the answer opened, so that Inkling can't think. Limits, effort level, reader and order are those of the first arm. The runner is [change.py](change.py) with its arm `once`. Second asks run together, in a second run.

## The marks

[The marker](marker.py) marks the last reply's function alone, as the program took it out. The host reads each reply beside the runner's report, before seeing the marks. The words are [the plan's](PLAN.md#the-marks): right, silent miss, open miss, unknown. Three things to add:

- A function that is still the old one after the last ask is an open miss.
- A reply that was cut is unknown. A first reply that was cut isn't asked again.
- Other code beside the function is dropped here, and that is no miss by itself. The result says how often it happened.

## The rule

**The thought arm stands as published: 4 right, 4 unknown, 104 minutes.** Nothing in it is asked or marked again. Its unknown replies and the rival's are settled in every possible way. So the thought has 4 to 8 right.

| Verdict | When | What a larger test has to use |
| --- | --- | --- |
| **The thought leads** | It has at least 2 more right in every way. So the rival's right and unknown replies together are at most 2 | Answers with a thought. The rival answers the same fresh requests as its comparison, and the thought has to lead there too |
| **The rival keeps up** | The thought has a lead of 2 in no way, so the rival has at least 7 confirmed right. It took less than 104 minutes, and leaves at least 2 confirmed silent misses | Answers in the rival's way. No thought is bought |
| **The rival keeps up, too few misses** | The same, with fewer than 2 silent misses even if every unknown reply of the rival were one | There is no larger test in this form, because too little is left to find |
| **Undecided** | Anything else | No larger test. At most a fresh screen of both ways, once the count shows enough supply. No test of internal signals is planned before that is settled |

**The price** is the whole time of both runs, each with its loading and checks, and of the program that takes the functions out. It isn't rounded, and it is held against 104 minutes, 2 seconds less than the thought took. If the rival takes 104 minutes or more, its first ask alone stays as a cheaper comparison for later, if that took less. The result also gives the tokens read and written for every ask, because the seconds for each token have varied between runs.

**What ten can settle,** by exact sums for independent replies ([every row](rival_chance.txt)). Price and silent misses are left out.

| Chance that a reply of the rival is right, if it isn't unknown | The thought leads | The rival keeps up | Undecided |
| ---: | ---: | ---: | ---: |
| 10% | 93% | 0% | 7% |
| 20% | 68% | 0% | 32% |
| 40% | 17% | 5% | 78% |
| 60% | 1% | 38% | 61% |
| 80% | 0% | 88% | 12% |

If 1 reply in 10 is also unknown, the first column falls: to 71% at 10%, 44% at 20% and 9% at 40%.

- **"The thought leads" can be wrong.** A rival that is right 4 times in 10 is as good as the thought's 4 confirmed, and still loses 17 times in 100. That is why the rival stays in the larger test.
- **"The rival keeps up" is hard to reach,** because the four cut thoughts might all have been right. It is meant to be: it ends the thought for this work.
- **A rival of middling strength ends undecided.** Then the ten haven't told us which way to use.

## Cost

| | Minutes |
| --- | ---: |
| First ask, if the answers are as long as before | about 55 |
| Second ask of 6 requests | about 33 |
| Second ask of all ten | about 55 |

These use the first arm's speed, and 2.5 minutes for loading. With all ten asked again, the rival costs as much as the thought and can't win by the rule. Memory peaked at 46.7 GB in both arms, and this is the same reader with the same window.

## Order

1. The reviewer reads this page and its scripts.
2. **A free check on replies that exist:** `rival.py take` on the first arm's ten. It has to call exactly six of them old.
3. `rival.py ask ITEMS QUESTIONS` writes the first asks, and `rival.py ask ITEMS SPARE --again` the second form of all ten. `change.py OUT FILE once --count` has to take both files, so that no second ask can fail on its length. The two sentences together add 33 to 47 tokens for the names we tried, and the longest request has 3,544 of 3,600. The hashes of the questions and the scripts are published.
4. The first run. The hash of its answers is pushed.
5. `rival.py take` on each reply, then `rival.py again ITEMS ANSWERS TAKES QUESTIONS2`. The hash of these questions is pushed before the second run, and that of its answers after it. **Nobody marks or reads a reply before both runs are over.**
6. `marker.py mark --report` on each last reply that was taken out and isn't the old function. The host's reading and the verdicts are hashed, and then compared.
7. `rival.py rule` prints the counts and the verdict. It prints totals only, so the result also says, in counts, what became of each kind of reply: against the first arm and against the thought.

**The host checks where each file comes from,** because the program compares ids only. Before a function is taken out, each run's receipt has to name the published hashes of its questions and of its answers, the arm `once` with the answer opened, and the count and limits above. The second questions have to be rows of the frozen second form, for exactly the replies that are still the old function, in the frozen order. Takes, functions taken out and marks of each run stay in a folder of their own.

A run that is stopped is void, and no part of it is marked.

## What is frozen

**2026-12-27, before any reply of the rival exists.**

| | sha256 |
| --- | --- |
| The ten first asks | `c3f3b964be9171454ace628bae7490e074a7db7df82372fbc92cd59ff8048f24` |
| The second form of all ten, whose rows the second asks have to be | `43a839f31e0b78a9f587312567f21124f20c648c70f4f32cb9ec87c0e891f0da` |
| rival.py | `ea04e8d58ad07a72ffc787c573315d44adb60d326c1249ef95435440354e8abe` |
| marker.py, change.py, template.py, the engine's list of pins and the packages | as in [what was frozen for the ten](FROZEN.md#hashes) |

The first asks have at most 3,564 tokens, and 24,435 in all. The second form has at most 3,579, and 24,594 in all. So every second ask fits the limit of 3,600. `change.py --count` counted them and loaded no model.

### After the first run

**2026-12-27. The first run is over, and the hash of its ten answers is published here before any reply is taken out, read or marked.**

| | sha256 |
| --- | --- |
| The ten answers of the first run | `9386964b7e133839bdcbe9ac89e9465e90f6d0c0ece60757429aa0388d9c86ee` |

It took 59 minutes 50 seconds with loading. All ten answers are there.

### Before the second run

**2026-12-27. A program took the one function out of each of the ten answers. Four came back as the old function and weren't cut, so four requests are asked a second time.** No reply has been read or marked.

| | sha256 |
| --- | --- |
| The four second asks | `45aad5606803f087183faeb3768040338ce53a0270246095837b3ac8b67cf4a5` |

They are the rows of the frozen second form for exactly these four, in its order. The host's check of the first run's receipt passed: it names the published questions and answers, the arm at once and the limits. Taking the functions out took 3.7 seconds.

### After the second run

**2026-12-27. The second run is over, and the hash of its four answers is published here before any reply of either run is read or marked.**

| | sha256 |
| --- | --- |
| The four answers of the second run | `095007ba058f301a780c54f34dbbc4dc897aac0a671aec79cd4e1e1b0b32edbc` |

It took 24 minutes 11 seconds with loading.

### Before the reading and the verdicts are compared

**2026-12-27. The host has read each request's last reply, and the marker has marked each last function that changed. Both are hashed here before they are compared.**

| | sha256 |
| --- | --- |
| The host's reading of the ten last replies | `65b0de412b74d76f28f6a54ecebd946909387f1d6fec1abab1d5b61c139deb38` |
| The marker's verdicts | `fcf859b3f50b4892441cb77c1ce2bf714d00392bde90b4ba0aab33c87fd29aa3` |

The receipt check of the second run passed. All four second replies ended, and taking their functions out took 2.2 seconds.

## Limits

- **The two sentences were written after we saw how these ten fail at once.** That favours the rival here. On fresh requests it may do worse.
- **The thought is only compared because it passed.** That favours the thought: its 4 of ten may be partly luck.
- The rival gets no help with the change itself. It is told only that the old function is wrong. A thought isn't told that, so a thought with the same sentence is a third way that nobody has tried.
- "Right" means that the commit's tests pass. The host has read the thought's replies to the same ten, so its reading of the rival's isn't fresh.
- Ten requests from six of one owner's repositories, one wording, one greedy reply for each ask. Requests, replies and marks stay private.
