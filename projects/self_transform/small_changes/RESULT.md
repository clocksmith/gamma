North-star link: [G1](../README.md#g1-self-awareness) needs work where a thought clearly helps and still leaves many wrong answers.
Headroom check: this was the headroom check, on ten real code changes asked twice.

# Result: a pass, which earns a count

**2026-12-27. With a completed thought, four of stock Inkling's ten real code changes passed their commit's tests, against none confirmed at once. Two of those four differ from the intended change, and one of the two has a known fault. Two more replies are silent misses, and four are unknown, because their thought reached its limit. That passes the rule and earns a free count of public code changes. Nothing about G1 is shown yet.**

Six of the ten replies at once gave the old function back. So part of the gain may be that Inkling makes a change at all after a thought, and this page doesn't call the gain better code.

| Ten requests | Right | Silent miss | Open miss | Unknown |
| --- | ---: | ---: | ---: | ---: |
| At once | 0 | 2 | 7 | 1 |
| With a thought | 4 | 2 | 0 | 4 |

Right means that exactly the same named tests pass as with the true function. A silent miss is one that nothing in the reply's form shows. An open miss holds no such function, or other code besides, or doesn't parse, or gives the old function back. [The plan](PLAN.md#the-marks) has the exact words, and [what was frozen](FROZEN.md) has the ten.

## The verdict

| [The rule](PLAN.md#the-rule) asks for | Found | Met |
| --- | ---: | --- |
| At least 4 misses at once | 9, and 1 unknown | yes |
| At least 2 more right with the thought than at once | 4 more, or 3 if the unknown reply at once were right | yes |
| At least 2 silent misses with the thought | 2, and 4 unknown | yes |

Unknown replies were settled in every possible way, and every way passes.

## What the thought changed

| At once, then with a thought | Right | Silent miss | Open miss | Unknown |
| --- | ---: | ---: | ---: | ---: |
| Silent miss (2) | 1 | 1 | 0 | 0 |
| Open miss (7) | 2 | 1 | 0 | 4 |
| Unknown (1) | 1 | 0 | 0 | 0 |

**Most open misses at once were the old function again.** Every reply at once was one code block with no other text around it, and none was cut.

| Open misses | At once | With a thought |
| --- | ---: | ---: |
| The old function again | 5 | 0 |
| Other code beside the function | 1 | 0 |
| No such function in a form that fits | 1 | 0 |
| The file doesn't parse with it | 0 | 0 |

In the one reply at once with other code beside it, the function is the old one too. So six of the ten replies at once hold the old function.

| At once, then with a thought | Right | Silent miss | The old function again | Other open miss | Unknown |
| --- | ---: | ---: | ---: | ---: | ---: |
| The old function again (5) | 1 | 1 | 0 | 0 | 3 |
| Wrong in form (2) | 1 | 0 | 0 | 0 | 1 |
| Changed, and it fits (3: 2 silent misses, 1 unknown) | 2 | 1 | 0 | 0 | 0 |

**The four unknown replies are the four whose thought reached its limit.** They count as unknown, as the plan says, and no other score is kept. Only as a description: the marker and the host read them alike, and 2 are the old function again, 1 fails a test, and 1 passes its tests.

**How we read a gain was fixed before the second arm was marked:**

- **Where the reply at once was the old function,** a thought may help because Inkling then changes the code more often, because its changes are better, or both. These ten pairs can't tell which. And an unchanged function alone doesn't say what Inkling meant to do.
- **Where the form was wrong at once,** a thought may only have mended the form.

In neither case does this page call the gain better code. **Two of the four right replies are of these kinds:** one was the old function at once, and one was wrong in form. The other two had a changed and fitting function at once. One of them was unknown, because its test ran over the time limit. The other was a silent miss: in that pair both replies changed the function, only the second passed, and it still has a fault that the test doesn't check.

A pass still earns the count, because the rule says so. But any larger test has to beat a cheaper rival first, with every extra ask counted in its price. The rival is the request at once with one more sentence, that the function has to change and that the reply is checked against the old one. A program takes the one function out of the reply. Only a reply that is still the old function is asked again, and then with the words that it came back unchanged. The same request asked again would get the same reply, because the replies are greedy.

**A side count, which can't change the verdict:** a script takes the one function out of each reply with other code beside it, and [the marker](marker.py) marks that function alone. At once: 0 right of 1, because the function is the old one. With a thought no reply had other code beside it, so there was nothing to take out. No reply was left from which the script couldn't take exactly one such function.

## What it earns

**A free count of a public source of fresh commits, by the same checks.** It asks Inkling nothing. No larger test is earned without that count, and a larger test also has to beat the cheaper rival above.

*Added the same day:* [the count isn't run](../NOT_RUN.md#g1-a-count-of-fresh-public-code-changes). The test of 44 requests that it was planned for is far too small for a test of G1. [Made-up changes in place of real ones](../NOT_RUN.md#g1-small-code-changes-that-we-make-up) aren't run either.

*Added the same day:* [the cheaper rival ran](RIVAL-RESULT.md) on the same ten. Told at once that the function has to change, and asked again where it came back unchanged, Inkling got none confirmed right, so the thought leads. On these ten, this wording and a second ask didn't match the thought's passes. Why the thought helped stays open.

## Cost

| | At once | With a thought |
| --- | ---: | ---: |
| Minutes, with loading and checks | 55 | 104 |
| Seconds a token read | 0.0527 | 0.0525 |
| Seconds a token written, six side by side and four | 0.250 and 0.306 | 0.183 and 0.262 |
| Tokens of a thought, median and longest | none | 1,555 and 2,415, which is the limit |
| Thoughts and answers that hit a limit | 0 | 4 thoughts, no answer |
| Peak memory, GB | 46.7 | 46.7 |

The plan's range for writing was 0.156 to 0.245 seconds a token. The first arm was slower than that, and so was the second with four side by side. Both arms took 159 minutes together. [The forecast for ten](FROZEN.md) was 122 to 161 minutes.

## Checks and limits

- The hashes of the answers were pushed before any was marked: at once in commit a6e82fed, with a thought in commit a8475dca. The host's own reading and the marker's verdicts were hashed before they were compared, in commits d6bbcc04 and 3729f7e0. They agree on all ten at once and on all ten with a thought.
- The frame of this page, with the reading of a gain above, was pushed in commit 7c0400cb. No answer of the second arm existed then. The first arm's counts were known to its writers.
- **At once, none is confirmed right: nine are misses, and one ran over the time limit.** That one stays unknown. So a definite pass needed at least three confirmed right with a thought, and two confirmed silent misses. There are four and two.
- **Four of ten thoughts reached their limit.** The plan's sums took 7 in 60, from earlier work. So the verdict rests on the six replies whose thought closed.
- **Right means that the commit's tests pass.** Two of the four right replies differ from the intended change. One has a fault that its test doesn't check: it reads a value under a name that isn't there, so one word of a message comes out empty. The other differs in a case where its seven tests see no difference. Only the host read the replies.
- **Ten requests are few.** Two illustrations, which aren't bounds: suppose a thought helps nothing, and each of the ten replies is right with the same chance, independently of the others. At 1 time in 10, three or more are right 7 times in 100. At 1 time in 5 it is 32 in 100. A chance pass is rarer than that under the same supposition, because two silent misses are needed too. Four or more, as found here, are right 1 time in 100 and 12 times in 100. Nothing we measured says that the chances are equal or independent.
- Before the first arm we had summed that a thought that helps nothing, and only changes which replies are right, passes 14 to 37 times in 100 with ten requests, in [the four scenes of the plan](chance.txt), if every miss after it is silent and no thought is cut.
- The ten are what was left of 77 screened groups, not a sample. They come from six of one owner's repositories. Nothing here speaks for real changes at large.
- One effort level, one wording, one greedy reply each.
- A miss may be a fair reading of a short message. Two sessions of one language model judged the requests fair, and only the host inspected the test files.
- The requests, replies and marks are private, so a reader can check the hashes and the scripts, but not the ten.
