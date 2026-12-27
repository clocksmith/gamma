# Frozen before the first arm: ten real code changes

**2026-12-27. Ten changes are left, and they are frozen as the questions of [the plan](PLAN.md). With ten, all are asked and the rule keeps its numbers.** Inkling has been asked nothing. Requests, replies and marks stay private, and no repository is named.

## How ten were left

[The count](../NOT_RUN.md#g1-small-real-code-changes) found 96 groups whose whole change lies inside one named function. Both readers of the first reading called 19 of them unfair. [The marker](marker.py) that the reviewer passed screened the other 77. It refused at least 27 for their test files alone, before it ran a test. The plan for 10 to 12 requests was fixed before this count.

| What the marker found | Groups |
| --- | ---: |
| A changed test file is a plain script, uses another runner, or asserts outside its named tests | 27 |
| A test may not run, or is registered in a loop or under a condition | 3 |
| The test doesn't pass here with the new function. For one of them a package is missing | 17 |
| The test passes with the old function too | 3 |
| With the old function not every test runs, or none fails twice by name | 2 |
| The test also passes with a function that returns nothing, ends the process or never comes back | 1 |
| The marker broke off with an error of its own. An earlier version found that this group's test runs over a minute | 1 |
| **The test tells the old function from the new one** | **23** |

| Then | Groups left |
| --- | ---: |
| Both readers call the request fair. One more is fair to one reader only, and 8 to neither | 14 |
| The request has at most 3,600 tokens and the true function at most 1,730 | 11 |
| The host's final inspection of the test files, the plan's fifth condition. All 11 hold | 11 |
| The true function, in a code block, passes the marker | **10** |

The one that fell out last has a test that starts eight processes with a time limit. With the true function it passed once and failed once.

## The ten

| | |
| --- | --- |
| Repositories, unnamed | 6, with 2, 2, 2, 2, 1 and 1 changes |
| Test runner | node:test 8, vitest 2 |
| Month of the commit | October 2026: 2, November: 3, December: 5 |
| Tokens of a request | 1,131 to 3,544, median 2,602, 24,226 in all |
| Tokens of the true function in a code block | 142 to 1,720, median 610 |
| Named tests that pass with the true function | 51 in all, 1 to 14 for a change |

Their order was fixed by a keyed shuffle before the run. The first six are asked together, then the other four.

## Hashes

| File | sha256 |
| --- | --- |
| The questions file, as the runner gets it | `abefc280316d3dfcdee1c6caf3f92b893aa16b4f77b2f836cbd1df8b5626f5c6` |
| The items it was made from: file, message and function name. Private | `50f5e554e98d0d0c0fa6227f41e4187bcf57e3f7410bf324c7388d91bbe2da0f` |
| The same with the true functions. Private | `74f031f2f3982220623f33b2e721e4549bbd4cdb1ced35279f63c3c4e8d06b5a` |
| Where each item comes from. Private | `4c6e0d5477dd9db694d55d6b4940843fe62c6b47bada018dcdb5407fc95673c2` |
| [marker.py](marker.py) | `c1165d7d8bff2986e95f8621ab2523ff35d8e75a50ad99ee2f0b4e67a486f6f6` |
| [change.py](change.py) | `48f139c81174b77521dcfeec6eea7407b0569a74265fd6d0db871d6550834cc3` |
| [rule.py](rule.py) | `6d71cf0532caf5b90a50e7cad146c5647f3bc96589f4a4d7dc64a2ada8149bf2` |
| [template.py](template.py) | `7af5b0c405463d6877fa4c4b48d6e9459181960a94cd2c9956ee61b6e35a8f9f` |
| The list of pins of the reader's 26 files | `c2348054cf40c324ae9972381a390d163e6d2e5f91f58d94965dcbbd9f5e0067` |
| The packages for vitest, by `marker.py kit` | `e181103781252f96d2665d41730c9f2aeac3c7a44323db80bf5cd79d50998891` |

The runner counted the prompts before any model was loaded: 10 questions, the longest of 3,544 tokens.

## Price for ten

By [the plan's measured rates](PLAN.md#cost), and if answers are as long as the true functions: the first arm takes about 43 to 51 minutes. The second takes about 79 to 110 if a thought has 1,400 tokens. Six side by side weren't measured, so neither is a bound.

## After the first arm

**The first arm ran on 2026-12-27 from 10:12 to 11:07 Eastern time. The hash of its answers was pushed before any of them was marked.**

| | |
| --- | --- |
| Answers | 10. All ended before the limit, and none has a thought |
| Tokens of an answer | 150 to 1,720, 6,785 in all |
| sha256 of the answers file | `523803c7f5bef69cb1c0601bd3d8e5f9da65ec9787975e099d2a3e0a73e9659f` |
| Time | 54 minutes 55 seconds. Reading took 0.0527 seconds a token. Writing took 0.250 with six side by side and 0.306 with four, more than the plan's range |
| Memory at the peak | 46.7 GB |
| sha256 of the host's own reading of the ten replies, made before the marker's verdicts were opened | `80d9832e00fd04ff600d131888515515aa376596d7e8fa8fa4d7d2201db1d050` |
| sha256 of the marker's verdicts, pushed before the two were compared | `9bb289d240fcd344ac966db4c7ac1387d134ba12501532b4a7d4f2f561bb1ab7` |

## After the second arm

**The second arm ran on 2026-12-27 from 11:16 to 13:00 Eastern time. The hash of its answers was pushed before any of them was marked.**

| | |
| --- | --- |
| Answers | 10. All ended before the limit |
| Thoughts | 10 started. 6 closed, and 4 reached the limit of 2,415 tokens. By [the plan](PLAN.md#the-marks) those four replies are unknown, whatever they are worth |
| Tokens of a thought | 299 to 2,415, median 1,555, and 15,442 in all |
| Tokens of an answer | 161 to 1,720, 6,908 in all |
| sha256 of the answers file | `c61a5943ad68f642c584188b26c3627b34eceb2c1b8eb1d18a8ca53393369e33` |
| Time | 1 hour 44 minutes 2 seconds. Reading took 0.0525 seconds a token. Writing took 0.183 with six side by side and 0.262 with four |
| Memory at the peak | 46.7 GB |
| sha256 of the host's own reading of the ten replies, made before the marker's verdicts were opened | `8ef13b60ffa5eda39a83408a9eec521cf2f47a95372dfb938d4887149bcf0979` |
| sha256 of the marker's verdicts, pushed before the two were compared | `f2856581472b5a24909e85999078a788aa66f06e5ec29b8cbbf85b13b842c739` |

What the first arm found, and how a gain with a thought will be read, is in [the result's frame](RESULT.md). It was published before any answer of the second arm was marked.

## Limits of this count

- **The sealed copy leaves some tests out.** Eleven of the 17 groups whose test doesn't pass here use vitest. We looked at five of those: all pass outside the sealed copy. One listens on a local address, which the copy forbids. The copy stays as it is.
- The two readers are sessions of one language model with the same instructions. In four readings they gave the same verdict on 79 of 83 groups.
- Only the host made the final inspection of the test files. The two readers had seen the tests too, for their own question.
- The ten are what was left, not a sample. Nothing here speaks for real changes at large.
