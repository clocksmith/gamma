North-star link: [G1](../GOALS.md#g1-self-awareness) needs work where a thought clearly helps and still leaves many wrong answers.
Headroom check: this was the headroom check, on ten real code changes asked twice.

> **A frame. It was written after the first arm was marked and its counts were known to the writer, and before any answer of the second arm was marked.** Each [?] is a number still to come. One of the three leads stays, and this note goes.

# Result: [one of the three]

- **If it passes:** With a thought, stock Inkling got [?] of ten real code changes right, against none confirmed at once, and [?] of its misses don't show in the reply. That earns a free count of public code changes, and nothing about G1 is shown yet.
- **If it stops:** With a thought, stock Inkling got [?] of ten real code changes right, against none confirmed at once, with [?] silent misses and [?] unknown. [What failed: the two more right, the two silent misses, or the two together, when every way of settling the unknown replies misses one of them.] So this design ends.
- **If there is no verdict:** [?] replies are unknown, one at once and [?] with a thought, and they allow both outcomes. So nothing is earned, and the ten aren't asked again.

| Ten requests | Right | Silent miss | Open miss | Unknown |
| --- | ---: | ---: | ---: | ---: |
| At once | 0 | 2 | 7 | 1 |
| With a thought | [?] | [?] | [?] | [?] |

A silent miss is one that nothing in the reply's form shows. An open miss holds no such function, or other code besides, or doesn't parse, or gives the old function back. [The plan](PLAN.md#the-marks) has the exact words, and [what was frozen](FROZEN.md) has the ten.

## The verdict

| [The rule](PLAN.md#the-rule) asks for | Found | Met |
| --- | ---: | --- |
| At least 4 misses at once | 9, and 1 unknown | yes |
| At least 2 more right with the thought than at once | [?] | [?] |
| At least 2 silent misses with the thought | [?] | [?] |

Unknown replies were settled in every possible way: [all ways agree, or they don't].

## What the thought changed

| At once, then with a thought | Right | Silent miss | Open miss | Unknown |
| --- | ---: | ---: | ---: | ---: |
| Silent miss (2) | [?] | [?] | [?] | [?] |
| Open miss (7) | [?] | [?] | [?] | [?] |
| Unknown (1) | [?] | [?] | [?] | [?] |

**Most open misses at once were the old function again.** Every reply at once was one code block with no other text around it, and none was cut.

| Open misses | At once | With a thought |
| --- | ---: | ---: |
| The old function again | 5 | [?] |
| Other code beside the function | 1 | [?] |
| No such function in a form that fits | 1 | [?] |
| The file doesn't parse with it | 0 | [?] |

In the one reply with other code beside it, the function is the old one too. So six of the ten replies at once hold the old function.

| At once, then with a thought | Right | Silent miss | The old function again | Other open miss | Unknown |
| --- | ---: | ---: | ---: | ---: | ---: |
| The old function again (5) | [?] | [?] | [?] | [?] | [?] |
| Wrong in form (2) | [?] | [?] | [?] | [?] | [?] |
| Changed, and it fits (3: 2 silent misses, 1 unknown) | [?] | [?] | [?] | [?] | [?] |

**How we read a gain was fixed before the second arm was marked:**

- **Where the reply at once was the old function,** a thought may help because Inkling then changes the code more often, because its changes are better, or both. These ten pairs can't tell which. And an unchanged function alone doesn't say what Inkling meant to do.
- **Where the form was wrong at once,** a thought may only have mended the form.

In neither case does this page call the gain better code. A pass still earns the count, because the rule says so. But any larger test has to beat a cheaper rival first, with every extra ask counted in its price. The rival is the request at once with one more sentence, that the function has to change and that the reply is checked against the old one. A program takes the one function out of the reply. Only a reply that is still the old function is asked again, and then with the words that it came back unchanged. The same request asked again would get the same reply, because the replies are greedy.

**A side count, which can't change the verdict:** after both sets of verdicts are hashed, a script takes the one function out of each reply with other code beside it, and [the marker](marker.py) marks that function alone. At once: 0 right of 1, because the function is the old one. With a thought: [?] right of [?]. Replies from which the script can't take exactly one such function are counted apart: [?].

## What it earns

[The row of the plan's table for this verdict: a free count of a public source, or the end of this design, or nothing.]

## Cost

| | At once | With a thought |
| --- | ---: | ---: |
| Minutes, with loading and checks | 55 | [?] |
| Seconds a token read | 0.0527 | [?] |
| Seconds a token written, six side by side and four | 0.250 and 0.306 | [?] |
| Tokens of a thought, median and longest | none | [?] |
| Thoughts and answers that hit a limit | 0 | [?] |
| Peak memory, GB | 46.7 | [?] |

The plan's range for writing was 0.156 to 0.245 seconds a token. The first arm was slower than that. [And the second.]

## Checks and limits

- The hashes of the answers were pushed before any was marked: at once in commit a6e82fed, with a thought in commit [?]. The host's own reading and the marker's verdicts were hashed before they were compared. They agree on all ten at once, and differ on [?] with a thought.
- **At once, none is confirmed right: nine are misses, and one ran over the time limit.** That one stays unknown. So a definite pass needs at least three confirmed right with a thought, and two confirmed silent misses.
- **Ten requests are few.** Two illustrations, which aren't bounds: suppose a thought helps nothing, and each of the ten replies is right with the same chance, independently of the others. At 1 time in 10, three or more are right 7 times in 100. At 1 time in 5 it is 32 in 100. A chance pass is rarer than that under the same supposition, because two silent misses are needed too. Nothing we measured says that the chances are equal or independent.
- Before the first arm we had summed that a thought that helps nothing, and only changes which replies are right, passes 14 to 37 times in 100 with ten requests, in [the four scenes of the plan](chance.txt), if every miss after it is silent and no thought is cut.
- The ten are what was left of 77 screened groups, not a sample. They come from six of one owner's repositories. Nothing here speaks for real changes at large.
- One effort level, one wording, one greedy reply each.
- A miss may be a fair reading of a short message. Two sessions of one language model judged the requests fair, and only the host inspected the test files.
- The requests, replies and marks are private, so a reader can check the hashes and the scripts, but not the ten.
