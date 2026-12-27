North-star link: [G1](../GOALS.md#g1-self-awareness) needs work where a thought clearly helps and still leaves many wrong answers. Real changes to real code may be such work.
Headroom check: this is the headroom check, on 12 requests asked twice. No published work of ours tells how often Inkling gets real changes wrong. A pass earns a count of more changes, and no test of G1.

# Plan: does a thought help Inkling with real code changes, and does it still get many wrong?

**Stock Inkling makes 12 real changes at once, and then the same 12 with a thought. The idea lives on if at least 4 are wrong at once, the thought mends at least 2 more than it spoils, and at least 2 are still wrong afterwards without showing it.** Nothing has been asked yet.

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

**The draw:** 12 at random from the usable groups, with at most 6 from one repository if the usable groups allow it. With fewer than 12 there is no test.

**Supply so far, to be counted again:** by an earlier marker, and before anyone read the test files, 26 groups were fair to both readers and had a test whose runner names each test, 15 with node:test and 11 with vitest. Their requests have 515 to 4,934 tokens, and their true functions 128 to 2,831. 20 of them fit the limits, 12 and 8, from eight repositories, with at most 8 from one.

## The two arms

Both get the same prompt, at effort 0.2, greedy, 12 side by side on Jupiter's processor. No solved example, no lookup, no second try.

- **At once:** the answer is opened for Inkling, so it can't think.
- **With a thought:** the same 12. It runs only if the first arm doesn't stop the test.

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
- **Silent miss:** the reply's code is the one function and nothing else, the file parses with it, it isn't the old function again, all the tests run, and one fails by name. Without that test nobody would see it.
- **Open miss:** the reply holds no such function, or other code besides, or the file doesn't parse with it, or it is the old function again.
- **Unknown:** the thought or the answer hit its limit, whatever the reply is worth. Or the run settles nothing, because it took over 60 seconds, or a test was skipped, cancelled or missing.

**The host reads every reply too,** beside the runner's own report on it (`mark --report`), and calls it right, silent, open or unknown before seeing the marker's verdict. **Where the two differ, the reply is unknown.**

The marker's filter is strict about the test files. Each one that tells the old function from the new has to catch, by itself, a function that returns nothing, one that ends the process and, for an async function, one that never comes back.

**Packages:** vitest and the libraries come from one fixed folder of 635 packages. The digest of their names and versions is `e181103781252f96d2665d41730c9f2aeac3c7a44323db80bf5cd79d50998891` (`marker.py kit`), and each mark made with them repeats it.

## The rule

[rule.py](rule.py) reads the marks and the host's reading, and prints counts only. **Unknown replies are settled in every possible way. Unless all ways agree, there is no verdict.**

1. **After the first arm:** if fewer than 4 would be misses even with every unknown reply counted as one, stop. The second arm isn't run.
2. **After the second arm:** a pass needs all three of these. Otherwise stop.
   - at least 4 misses at once,
   - at least 2 more right with the thought than at once,
   - at least 2 silent misses with the thought.

| Verdict | What follows |
| --- | --- |
| Pass | **A free count of a public source of fresh commits,** by the same checks. Nothing about G1 is shown yet, and no larger test is earned without that count |
| Stop | This design ends. Nobody picks easier or harder changes from the same repositories |
| No verdict | Nothing is earned, and the 12 aren't asked again |

**What luck does,** by exact sums for independent requests ([every row](chance.txt)). The columns show how often the test passes. In the last one, 7 of 60 thoughts hit the limit, as in earlier work that wasn't code changes.

| Mended / spoiled / wrong both times / right both times | Every miss after a thought is silent | Half of them are | All silent, some cut |
| --- | ---: | ---: | ---: |
| No help: .20 / .20 / .20 / .40 | 23% | 13% | 13% |
| No help and hard: .10 / .10 / .60 / .20 | 16% | 14% | 11% |
| Easy: .10 / .05 / .10 / .75 | 8% | 3% | 3% |
| A thought mends nearly all: .50 / .02 / .08 / .40 | 33% | 11% | 25% |
| Half wrong, half of it mended: .25 / .05 / .25 / .45 | 61% | 34% | 39% |
| Two thirds wrong, half of it mended: .33 / .03 / .33 / .31 | 85% | 57% | 68% |
| Much help: .40 / .05 / .30 / .25 | 87% | 57% | 74% |

**So a pass is weak evidence.** Where a thought gives no help at all, it still comes up to 23 times in 100. That is why it earns only a count. A stop is weak too if half the misses are open.

## Cost

Reading took 0.042 seconds a token in earlier runs, and writing 0.156 to 0.172 with 12 at once and a window of 5,120. This window is longer, so it may cost more. **The host prices long made-up requests on Jupiter before the 12 are fixed.**

| Minutes for 12 requests | At once | With a thought |
| --- | ---: | ---: |
| Typical, as a guess: 2,000 read, 700 for the answer, 1,400 for the thought | 39 to 41 | 82 to 89 |
| Every limit reached | 98 to 105 | 174 to 188 |

**So the two arms take about 2 hours, and at most about 5.** Loading and the reader's own checks come on top, once for each arm. That is more than [the hour that a screen usually gets](../GOALS.md#execution-order), and it's done only while the processor is idle. A run that is stopped is void, and no part of it is marked.

**Memory:** about 62 GB at the peak. Earlier runs peaked at 27.8 GB with a window of 1,024 and 37.7 with 3,072. That is about 23 GB and the cache, and the cache takes 39 GB here. 96 of Jupiter's 122 GB are available beside its Inkling service.

## Order

1. The reviewer reads this page and its scripts once.
2. The host counts the usable groups again, reads the test files of each, and only then draws the 12. The hashes of the requests and of the scripts are published.
3. `template.py ask ITEMS.jsonl QUESTIONS.jsonl`, then `change.py OUT QUESTIONS.jsonl once --count`, which loads no model.
4. `change.py OUT QUESTIONS.jsonl once` runs. The hash of its answers is published before any is marked.
5. `marker.py mark --report` runs on each reply. The host reads the replies and the reports, not the verdicts. The reading and the verdicts are both hashed, and then compared.
6. `rule.py once` says whether to go on.
7. Steps 3 to 5 again with `think`, then `rule.py both`.

[change.py](change.py) is [weak.py](../weak_spots/weak.py) with other limits and two arms. It runs in the same folder of files, with template.py beside it.

## Limits

- Twelve requests, one wording, one effort level, one greedy reply each. They come from one owner's repositories, and changes from one repository may resemble each other.
- **Chosen to fit.** The limits leave out long files and long functions, and the marker leaves out commits whose tests it can't trust. So nothing here speaks for real changes at large.
- **Unknown replies cost a verdict, not a miss.** The table above counts cut thoughts only. Unsettled runs and differing readings add to them.
- **A wrong reply may be a fair reading of a short message.** The two readers are the only guard against that. They are sessions of one language model.
- The commit's test may miss a mistake, or refuse another good solution.
- 20 of the 24 blocks see only the latest 1,024 tokens directly. With a long file or a long thought, part of the file is out of that view when the answer starts.
- The commits may have been written with the help of a model.
