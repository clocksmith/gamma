North-star link: [G1](../README.md#g1-self-awareness) needs work where a thought clearly helps and still leaves many wrong answers. If a cheaper way helps as much, it isn't the thought that helps.
Headroom check: [with a thought](RESULT.md) 4 of ten real code changes passed their tests. This page asks whether a cheaper way gets as many of the same ten.

# Result: the thought leads the cheaper rival

**2026-12-27. Told at once that the function has to change, and asked a second time where the old function came back, stock Inkling got none of the ten real code changes confirmed right. With a thought it got 4. Two of the rival's replies are unknown, so the thought leads by at least 2 however the unknown replies turn out. By [the rule](RIVAL.md#the-rule) the thought leads. Nothing about G1 is shown, and no larger test on code changes is planned.**

The second ask changed nothing: all four requests that were asked again gave the old function back again.

| Ten requests | Right | Silent miss | Open miss | Unknown | Minutes |
| --- | ---: | ---: | ---: | ---: | ---: |
| At once | 0 | 2 | 7 | 1 | 55 |
| At once, told that the function has to change, with a second ask | 0 | 2 | 6 | 2 | 84 |
| With a thought | 4 | 2 | 0 | 4 | 104 |

The first and the last row are [the earlier result](RESULT.md). The words are [the plan's](PLAN.md#the-marks). For the rival, a function that is still the old one after the last ask is an open miss, and a reply that was cut is unknown.

## The verdict

| [The rule](RIVAL.md#the-rule) says | Found |
| --- | --- |
| The thought leads if the rival's right and unknown replies together are at most 2 | 0 right and 2 unknown, so 2 |

The thought has 4 to 8 right and the rival 0 to 2. In every way of settling the unknown replies the thought has at least 2 more. `rival.py rule` printed the counts above and this verdict.

**What the verdict stands for:** if a larger test on code changes is ever bought, it asks with a thought. The rival answers the same fresh requests as its comparison, and the thought has to lead there too. Both larger tests that we looked at [aren't run](../NOT_RUN.md#g1-a-count-of-fresh-public-code-changes), for reasons that this result doesn't touch. Neither reopens.

## What the sentence changed

**It made Inkling change no function that it had left unchanged at once.** A program took the one function out of each reply.

| | Old function | Changed | No one function |
| --- | ---: | ---: | ---: |
| First replies, ten | 4 | 3 | 3 |
| Second replies, of the four asked again | 4 | 0 | 0 |

- **The three that changed are the three requests that changed at once.** Two of them hold the same function as at once, but for spaces. Two are silent misses again, and one ran over the marker's 60 seconds again.
- **The four that held the old function held it at once too,** and held it a third time when told that it came back unchanged.
- **Three replies held no function that the program could take.** One was cut at its limit of 2,170 tokens. One was broken code. One was the old body in a form that doesn't fit its file. At once, two of these three requests held the old function.
- No reply held other code beside its function.

**On these ten, this wording and a second ask didn't match the thought's passes.** Why the thought helped stays open.

**Request by request, in counts.** Against the first arm at once: both silent misses stayed silent misses, six of the seven open misses stayed open, one open miss became unknown because its answer was cut, and the unknown reply stayed unknown. Against the thought:

| With a thought | Rival: right | silent miss | open miss | unknown |
| --- | ---: | ---: | ---: | ---: |
| 4 right | 0 | 1 | 2 | 1 |
| 2 silent misses | 0 | 1 | 1 | 0 |
| 4 unknown | 0 | 0 | 3 | 1 |

## Cost

| | First run | Second run | Together |
| --- | ---: | ---: | ---: |
| Requests | 10 | 4 | |
| Tokens read | 24,435 | 10,994 | 35,429 |
| Tokens written | 8,255 | 2,410 | 10,665 |
| Minutes, with loading | 59.8 | 24.2 | 84.0 |
| Minutes to take the functions out | | | 0.1 |
| **The price, in minutes** | | | **84.1** |
| The thought, for comparison | | | 104 |

The lengths of single requests and answers stay private. [The plan](RIVAL.md#cost) took about 55 minutes for the first run. It was longer, because the answers were: 8,255 tokens against 6,785 at once. Memory peaked at 46.7 GB in the first run and 40.2 GB in the second. Marking three functions took two more minutes, which no arm's price counts.

The rival is 20 minutes cheaper than the thought and buys nothing with them. The second run's 24 minutes bought four old functions.

## Checks and limits

- **Every hash came before its step.** The first answers' hash was pushed in commit 990526af before a function was taken out. The second questions' hash was pushed in commit e2c815bb before the second run, and the second answers' hash in commit e750e24f before any reply was read or marked. The host's reading and the marker's verdicts were hashed in commit 07bee9b4 before they were compared. They differ on none of the nine replies that ended. The tenth was cut, which is unknown by the plan whatever it holds.
- Both receipts name the published hashes of their questions and answers, the arm at once with the answer opened, and the plan's limits. The four second asks are rows of the frozen second form, for exactly the replies that were still the old function.
- **Even if both unknown replies were right, the thought would lead by at least 2.** One was cut, and one ran over the marker's time limit.
- **"The thought leads" can still be wrong.** By [the plan's sums](RIVAL.md#the-rule), a rival that is right 4 times in 10 loses 17 times in 100, if its replies are independent and none is unknown. This one had none confirmed right.
- **The two sentences were written after we saw how these ten fail at once.** That favours the rival, and it still got none confirmed right.
- **The thought is only compared because it passed.** That favours the thought: its 4 of ten may be partly luck.
- A thought with the rival's sentence is a third way that nobody has tried.
- "Right" means that the commit's tests pass. The host had read the thought's replies to the same ten, so its reading of the rival's wasn't fresh. It read each last reply before seeing a verdict.
- Another job ran on the same machine for one minute of the first run, at low priority. Its effect on the time wasn't measured, and the verdict doesn't turn on minutes.
- Ten requests from six of one owner's repositories, one wording, one greedy reply for each ask. Requests, replies and marks stay private, so a reader can check the hashes and the scripts, but not the ten.
