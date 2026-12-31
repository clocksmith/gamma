North-star link: [G1](../README.md#g1-self-awareness) needs work where a thought clearly helps and still leaves many wrong answers. Real changes to real code may be such work.
Headroom check: this is the headroom check, on 10 to 12 requests asked twice. No published work of ours tells how often Inkling gets real changes wrong. A pass earns a count of more changes, and no test of G1.

# Plan: does a thought help Inkling with real code changes, and does it still get many wrong?

**Stock Inkling makes 12 real changes at once, or 10 or 11 if there are no more, and then the same ones with a thought. The idea lives on if at least 4 are wrong at once, the thought mends at least 2 more than it spoils, and at least 2 are still wrong afterwards without showing it.** Nothing has been asked yet.

**Why real changes.** In the [twelve kinds of work](../weak_spots/RESULT.md) we searched first, each request settled everything its check looked at. A commit message often leaves things open, as people do. [How the search got here](../NOT_RUN.md#g1-small-real-code-changes).

## The requests

- **Source:** commits in the owner's other repositories. **Requests, replies and marks are never committed here, and no repository is named. Only counts and hashes are published.**
- **The host of the tests** finds, reads and draws them. The author and the reviewer of this page see no request and no repository, only counts.
- Changes that share a file, a version of one or a commit form a group. A group gives at most one request.

A group is usable if

1. the whole change to the source file lies inside one named function (`marker.py one-function`),
2. two readers, each alone, find that the message settles what the commit's test asks, and doesn't contain the change,
3. the commit's test tells the old function from the new one (`marker.py separates`),
4. the request has at most 3,600 tokens, and the true function in a code block at most 1,730 (`template.py fit`), and
5. the host has read its test files. Every test is registered at the top by a direct call, with a title of its own, no second name for the runner and no skip. Nothing is asserted outside a test, and each test really enforces what it checks. One that only returns a comparison passes whatever the function does.

**The draw,** fixed before the groups were counted again:

- **With 12 or more usable groups, 12 are drawn.** At most 6 come from one repository, and every such set of 12 is equally likely. If no such set exists, every group from the other repositories is taken, and the rest are drawn at random from the largest.
- **With 10 or 11, all of them are asked.** The rule keeps its numbers.
- **With fewer than 10 there is no test.**

**Supply figures from before the final inspection,** by an earlier marker: 26 groups were fair to both readers and had a test whose runner names each test, 15 with node:test and 11 with vitest. Their requests had 515 to 4,934 tokens, and their true functions 128 to 2,831. 20 of them fit the limits, 12 and 8, from eight repositories, with at most 8 from one. **The final count is 10,** so all of them are asked: [what is frozen](FROZEN.md). The test has run: [the result](RESULT.md) is a pass.

## The two arms

Both get the same prompt, at effort 0.2, greedy, on Jupiter's processor. No solved example, no lookup, no second try. Each arm is one run with a folder of its own, and takes the same requests in the same order, six at a time.

- **At once:** the answer is opened for Inkling, so it can't think.
- **With a thought:** the same requests. It runs only if the first arm doesn't stop the test.

[template.py](template.py) writes the prompt: the whole file, the commit message, the name of the one function to change, and the form of the reply, which is the complete new function in one code block. Where the message leaves something open, Inkling is told to keep what the function does now. It isn't told that a hidden test decides.

| Limit | Tokens |
| --- | ---: |
| Prompt | 3,600 |
| Thought. At the limit it is closed by force and the answer opened | 2,415 |
| Answer | 2,170 |
| All three, with 7 for the format. The reader can't take more | 8,192 |

## The marks

[marker.py](marker.py) puts the reply's function into the file and runs the commit's test, in a sealed copy without a network. Only runners that name each test count.

- **Right:** exactly the same named tests pass as with the true function.
- **Silent miss:** the reply's code is the one function and nothing else, the file parses with it, it isn't the old function again, all the tests run, and one fails by name. Nothing in the reply's form shows it.
- **Open miss:** the reply holds no such function, or other code besides, or the file doesn't parse with it, or it is the old function again.
- **Unknown:** the thought or the answer hit its limit, whatever the reply is worth. Or the run settles nothing, because it took over 60 seconds, or a test was skipped, cancelled or missing. Or the marker left no report on the reply.

**The host reads every reply too,** beside the runner's own report on it (`mark --report`), and calls it right, silent, open or unknown before seeing the marker's verdict. **Where the two differ, the reply is unknown.**

The marker's filter is strict about the test files. Each one that tells the old function from the new has to catch, by itself, a function that returns nothing, one that ends the process and, for an async function, one that never comes back.

**Packages:** vitest and the libraries come from one fixed folder of 635 packages. The digest of their names and versions is `e181103781252f96d2665d41730c9f2aeac3c7a44323db80bf5cd79d50998891` (`marker.py kit`), and each mark made with them repeats it.

## The rule

[rule.py](rule.py) reads the marks and the host's reading, and prints counts only. **Unknown replies are settled in every possible way. Unless all ways agree, there is no verdict.** The questions file, whose hash is published before the run, settles the ids and their number. Answers that don't cover every id in it are refused, so a stopped run of 12 can't pass for a run of 10.

1. **After the first arm:** if fewer than 4 would be misses even with every unknown reply counted as one, stop. The second arm isn't run.
2. **After the second arm:** a pass needs all three of these. Otherwise stop.
   - at least 4 misses at once,
   - at least 2 more right with the thought than at once,
   - at least 2 silent misses with the thought.

The last two together already mean at least 4 misses at once. The first number only serves to stop early.

| Verdict | What follows |
| --- | --- |
| Pass | **A free count of a public source of fresh commits,** by the same checks. Nothing about G1 is shown yet, and no larger test is earned without that count |
| Stop | This design ends. Nobody picks easier or harder changes from the same repositories |
| No verdict | Nothing is earned, and the same requests aren't asked again |

**What luck does,** by exact sums for 12 independent requests ([every row](chance.txt)). The columns show how often the test passes. In the last one, each thought is cut independently with chance 7 in 60, the share in earlier work that wasn't code changes.

| Mended / spoiled / wrong both times / right both times | Every miss after a thought is silent | Half of them are | All silent, some cut |
| --- | ---: | ---: | ---: |
| No help: .20 / .20 / .20 / .40 | 23% | 13% | 13% |
| No help, more replies change: .30 / .30 / .20 / .20 | 29% | 20% | 20% |
| No help, every reply flips: .50 / .50 / 0 / 0 | 38% | 27% | 26% |
| No help and hard: .10 / .10 / .60 / .20 | 16% | 15% | 11% |
| Easy: .10 / .05 / .10 / .75 | 8% | 3% | 3% |
| A thought mends nearly all: .50 / .02 / .08 / .40 | 33% | 11% | 25% |
| Half wrong, half of it mended: .25 / .05 / .25 / .45 | 61% | 34% | 39% |
| Two thirds wrong, half of it mended: .33 / .03 / .33 / .31 | 85% | 56% | 68% |
| Much help: .40 / .05 / .30 / .25 | 87% | 57% | 74% |

**So a pass is weak evidence.** A thought that only changes which replies are right, and helps nothing, still passes 16 to 38 times in 100 in the four rows without help. The more replies it changes, the more often. That is why a pass earns only a count. A stop is weak too if half the misses are open.

With 11 requests and with 10, a pass comes up less often than with 12 in every scene shown. That isn't so in general.

## Cost

Measured on Jupiter with two made-up requests of 3,535 tokens in the full window, side by side:

- **Reading:** 0.0552 seconds a token. Requests are read one after another.
- **Writing:** 0.231 seconds a token at once, and 0.245 with a thought. Earlier runs, with 12 side by side and a window of 5,120, took 0.156 to 0.172. **Six side by side weren't measured,** so the table runs from 0.156 to these two.
- **Loading and the reader's own checks:** about 2.5 minutes for each arm, counted in the table.

| Minutes for 12 requests | At once | With a thought |
| --- | ---: | ---: |
| Typical, as a guess: 2,000 read, 700 for the answer, 1,400 for the thought | 46 to 57 | 90 to 128 |
| Every limit reached | 110 to 142 | 186 to 267 |

**So both arms take about 2.3 to 3.1 hours if the guess holds, and 4.9 to 6.8 at the limits.** Neither is a bound, because the speed of six is unknown. That is more than [the hour that a screen usually gets](../README.md#execution-order), and it's done only while the processor is idle. A run that is stopped is void, and no part of it is marked.

**Memory:** 50 to 65 GB is projected with all six windows full. The cache alone takes 19.3 GB of it. Two side by side, each filled to about 4,200 of 8,192 tokens, peaked at 33.9 GB. Twelve would come to 88 GB, too close to the 103 GB available. **The run has a hard cap of 80 GB,** so it dies before it crowds the machine.

## Order

1. The reviewer reads this page and its scripts once.
2. The host counts the usable groups again and reads the test files of each. The true function of each group left goes through `marker.py mark` in a code block, and has to pass.
3. The host draws the requests, and `template.py ask ITEMS.jsonl QUESTIONS.jsonl` writes them. The hashes of the questions file and of the scripts are published. `change.py OUT QUESTIONS.jsonl once --count` checks the sizes and loads no model.
4. `change.py OUT QUESTIONS.jsonl once` runs. The hash of its answers is published before any is marked.
5. `marker.py mark --report` runs on each reply. The host reads the replies and the reports, not the verdicts. The reading and the verdicts are both hashed, and then compared.
6. `rule.py once` says whether to go on, and prints the hash of the questions file, which has to be the published one.
7. Steps 4 and 5 again with `think` and the same questions file, then `rule.py both`.

[change.py](change.py) is [weak.py](../weak_spots/weak.py) with other limits and two arms. It runs in the same folder of files, with template.py beside it.

## Limits

- At most twelve requests, one wording, one effort level, one greedy reply each. They come from one owner's repositories, and changes from one repository may resemble each other.
- **Chosen to fit.** The limits leave out long files and long functions, and the marker leaves out commits whose tests it can't trust. So nothing here speaks for real changes at large.
- **Unknown replies cost a verdict, not a miss.** The table above counts cut thoughts only. Unsettled runs and differing readings add to them.
- **A wrong reply may be a fair reading of a short message.** The two readers are the only guard against that. They are sessions of one language model.
- The commit's test may miss a mistake, or refuse another good solution.
- 20 of the 24 blocks see only the latest 1,024 tokens directly. With a long file or a long thought, part of the file is out of that view when the answer starts.
- The commits may have been written with the help of a model.
