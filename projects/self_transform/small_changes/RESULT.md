North-star link: [G1](../GOALS.md#g1-self-awareness) needs work where a thought clearly helps and still leaves many wrong answers.
Headroom check: this was the headroom check, on ten real code changes asked twice.

> **A frame, written while the second arm ran and before any of its answers was marked.** Each [?] is a number still to come. One of the three leads stays, and this note goes.

# Result: [one of the three]

- **If it passes:** With a thought, stock Inkling got [?] of ten real code changes right, against [?] at once, and [?] of its misses don't show in the reply. That earns a free count of public code changes, and nothing about G1 is shown yet.
- **If it stops:** With a thought, stock Inkling got [?] of ten real code changes right, against [?] at once, with [?] silent misses. The rule asked for [the number that failed], so this design ends.
- **If there is no verdict:** [?] of the ten replies with a thought are unknown, and they could decide it either way. So nothing is earned, and the ten aren't asked again.

| Ten requests | Right | Silent miss | Open miss | Unknown |
| --- | ---: | ---: | ---: | ---: |
| At once | [?] | [?] | [?] | [?] |
| With a thought | [?] | [?] | [?] | [?] |

A silent miss is one that nothing in the reply's form shows. An open miss holds no such function, or other code besides, or doesn't parse, or gives the old function back. [The plan](PLAN.md#the-marks) has the exact words, and [what was frozen](FROZEN.md) has the ten.

## The verdict

| [The rule](PLAN.md#the-rule) asks for | Found | Met |
| --- | ---: | --- |
| At least 4 misses at once | [?] | [?] |
| At least 2 more right with the thought than at once | [?] | [?] |
| At least 2 silent misses with the thought | [?] | [?] |

Unknown replies were settled in every possible way: [all ways agree, or they don't].

## What the thought changed

| At once, then with a thought | Right | Silent miss | Open miss | Unknown |
| --- | ---: | ---: | ---: | ---: |
| Right | [?] | [?] | [?] | [?] |
| Silent miss | [?] | [?] | [?] | [?] |
| Open miss | [?] | [?] | [?] | [?] |
| Unknown | [?] | [?] | [?] | [?] |

**The kinds of open miss** say whether a thought helped with the code or only with the form of the reply:

| Open misses | At once | With a thought |
| --- | ---: | ---: |
| Other code beside the function | [?] | [?] |
| No such function, or more than one | [?] | [?] |
| The file doesn't parse with it | [?] | [?] |
| The old function again | [?] | [?] |

**How we read this was fixed before the second arm was marked.** If most replies that the thought mends were open misses at once, the gain may be one of form. Then a pass still earns the count, because the rule says so, but this page doesn't call it better code. A cheaper rival has to be tried first in any larger test: the same request at once, with a program that takes the one function out of the reply.

## What it earns

[The row of the plan's table for this verdict: a free count of a public source, or the end of this design, or nothing.]

## Cost

| | At once | With a thought |
| --- | ---: | ---: |
| Minutes, with loading and checks | [?] | [?] |
| Seconds a token, read | [?] | [?] |
| Seconds a token written, six side by side and four | [?] | [?] |
| Tokens of a thought, median and longest | none | [?] |
| Thoughts and answers that hit a limit | [?] | [?] |
| Peak memory, GB | [?] | [?] |

The plan's range for writing was 0.156 to 0.245 seconds a token. [Whether it held.]

## Checks and limits

- The hashes of the answers were pushed before any was marked: at once in commit [?], with a thought in commit [?]. The host's own reading and the marker's verdicts were hashed before they were compared. They differ on [?] and [?] of the ten.
- **Open misses at once:** [?] of [?] are of form, by the table above. [What that leaves open.]
- **Ten requests are few.** Even a thought that helps nothing, and only changes which replies are right, passes 14 to 37 times in 100 with ten requests in [the four scenes we summed](chance.txt), if every miss after it is silent and no thought is cut.
- The ten are what was left of 77 screened groups, not a sample. They come from six of one owner's repositories. Nothing here speaks for real changes at large.
- One effort level, one wording, one greedy reply each.
- A miss may be a fair reading of a short message. Two sessions of one language model judged the requests fair, and only the host inspected the test files.
- The requests, replies and marks are private, so a reader can check the hashes and the scripts, but not the ten.
