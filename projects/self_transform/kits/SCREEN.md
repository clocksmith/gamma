# Screen: Inkling reads, a program finds the kit

North-star link: [G4](../README.md#g4-specialization) needs a skill that a weight change adds and that stock Inkling with cheap help doesn't have. This asks the cheapest help first.
Headroom check: [step 0](STEP0.md#after-the-marker)'s program alone got 27 of 32. If stock Inkling as its reader gets 30, an adapter could match it and never win clearly.

**Stock Inkling reads each of 32 fresh messages and names four facts. A program looks up the kit. With 30 or more right the made-up catalog is dropped, and nothing is trained.** [It ran and got 29](#after-the-marker), one short of the stop.

**A stop is a decision on spending.** A model that reads has a cost too. So a stop wouldn't show that an adapter could never save time.

## The one arm

1. **Inkling gets [one prompt](prompt.txt) with the message in it,** and answers at once: greedy, effort 0.2, its answer opened so that it can't think. It never sees the catalog.
2. **It names four facts** as one JSON object: the machine, the serial number, the job, and the options that are fitted.
3. **[The program](behind.py) finds the kit** from these four facts alone. It never goes back to the message.

**Fair access.** The prompt was written by a separate session of a language model. It had one public catalog, solved cases in wording A and the tokenizer, and was told to open nothing else. Nothing enforced that: it is the session's own report. Those are the means that `lookup`'s author had. No model was run on it. Three solved messages stand in it. This page's author has seen wording B, and didn't touch the prompt.

## From the four facts to the kit

| Fact | How it reaches the catalog |
| --- | --- |
| `machine` | The name matching of [`lookup`](lookup.py), unchanged: the nearest name, older name or plate code. No match within its limits means no kit |
| `serial` | A whole number, or a text of digits alone. The revision is the last one that starts at or below it. Below the first there is no kit |
| `job` | Exactly one of the eight names |
| `options` | A list of any of the four names. If the machine has an exception for this job and a listed option, its kit counts |

At the end a withdrawn kit is replaced by its successor.

**What can't be used counts as wrong,** and is never asked again or mended by hand:

- an answer that is unfinished after 100 tokens. One that ends at exactly 100 counts
- anything but one JSON object with exactly these four keys. One code fence around it is allowed, and no word beside it
- a value of another kind than the table takes
- a machine that matches nothing, or a serial number below the machine's first

The program prints how many answers fell out for each reason. It refuses a run with other questions, other settings, a missing or doubled answer, or a thought.

## The rule

[The marker](judge.py) prints totals only.

| Right of 32 | What follows |
| --- | --- |
| 30 or more | The catalog is dropped. Nothing is trained on it |
| 29 or fewer | Nothing is shown for an adapter. The arms where Inkling answers from looked-up passages, at once and with a thought, get their own page and fresh pairs |

The 30 is step 0's bar, for the same reason: [the goal](../README.md#g4-specialization) calls two fewer right a match.

**`lookup` alone answers the same 32,** for comparison. The marker counts the requests that only one of the two got right. This isn't another draw for step 0, and it can't stop anything.

**How often luck decides,** if each request were independent of the others. The two of a pair share their wording, so the true spread is probably wider.

| True share right | 99% | 97% | 95% | 92% | 90% | 85% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Chance of 30 or more | 99.6% | 93% | 79% | 52% | 37% | 12% |

## Cost

The prompt has 793 tokens before a message is put in. On three public draws the 32 whole prompts take 27,522 to 27,651 tokens, the longest 885. Inkling reads the common part anew for each message. Sharing it would save time, and needs a runner that this screen doesn't have.

| | Practice, 4 messages | The test, 32 messages |
| --- | ---: | ---: |
| Tokens read | 3,375 | about 27,600 |
| Tokens written, at about 50 an answer | 200 | 1,600 |
| Minutes | 6 to 7 | 28 to 33 |
| Minutes if every answer takes 100 tokens | 7 to 8 | 33 to 41 |

- **Rates measured in earlier runs:** reading 0.047 to 0.055 seconds a token, writing 0.156 to 0.172 with 12 side by side and about 0.25 to 0.31 with four to six. Loading and the reader's own checks take about 2.5 minutes, counted in each column.
- **Not measured:** this window of 2,048 tokens, and how long the answers are. So these are estimates, not bounds. The run is cut at 60 minutes, and a cut run is void.
- **Memory:** about 40 GB is projected, from a peak of 46.7 GB for six windows of 8,192 tokens. The run has a hard cap of 50 GB. It starts only with 80 GB available and stops itself under 30 GB.

## Order

1. The reviewer reads this page and its scripts.
2. **Practice, on four public messages in wording A.** It only shows whether the answers can be used. If one can't, only the prompt's words on the form of the answer may change, by the prompt's author, and practice is run once more. That one change is for a fault of form alone: no JSON, other keys, or a value of another kind. A wrong fact or a machine that the catalog lacks changes nothing. The prompt is frozen after it.
3. The host draws the pairs with a new seed that it keeps. The hashes of the draw, the prompt, the questions and `lookup`'s answers are pushed. Every draw names its requests alike, so each later step is checked against these hashes.
4. The test runs once, when G1 leaves the processor idle.
5. The hashes of Inkling's answers and of the kits found from them are pushed. Then the marker runs once.

## How to run it

`KIT` is a folder on Jupiter with the files that [KIT-PINS.sha256](KIT-PINS.sha256) names, and that list. All but [kit_read.py](kit_read.py) and [kit_read.sh](kit_read.sh) are the reader's files of [an earlier run](../weak_spots/MADE.sha256).

Practice, first here, then on Jupiter in `KIT`, then here again with the folder `practice` copied back as `RUN`:

    python3 behind.py practice prompt.txt OUT
    MODEL=... ./kit_read.sh count questions.jsonl
    MODEL=... ./kit_read.sh read practice questions.jsonl
    python3 behind.py find OUT/catalog.json OUT/questions.jsonl RUN OUT/practice.json

The test:

    python3 catalog.py SEED OUT
    python3 lookup.py OUT/catalog.json OUT/requests.jsonl OUT/lookup.json
    python3 behind.py ask prompt.txt OUT/requests.jsonl OUT/questions.jsonl
    MODEL=... ./kit_read.sh count questions.jsonl
    MODEL=... ./kit_read.sh read test questions.jsonl
    python3 behind.py find OUT/catalog.json OUT/questions.jsonl RUN OUT/reader.json
    python3 judge.py OUT/key.json OUT/reader.json OUT/lookup.json

Only `questions.jsonl` goes to Jupiter: no catalog, no key. `count` loads no model and refuses a prompt that leaves no room for a whole answer in the window. [The tests](test_screen.py) take the tokenizer as their argument.

## After the practice and the draw

**Practice ran once and all four answers could be used, so the prompt stays as it was and is frozen. The host then drew 32 fresh requests, on 2026-12-27 at 16:19 ET, with a new seed that it keeps. Inkling hasn't been asked them yet.** These hashes were pushed before the test ran.

| File | sha256 |
| --- | --- |
| prompt.txt | `23d53a55c4c2718b56efc7aa98c2d23b305bbc11e0d9f9d85f7df6c9e61814ca` |
| catalog.json of the draw | `35de06b19a1ce44dd9197f4967eb0342e0196c3ab4050bf6c2002f1bf1abb133` |
| examples.jsonl, the solved cases | `d15d9f042492b4ce990c5e9e261231b3f3e550cee60d79393ca289001eeceedb` |
| requests.jsonl | `f9acea571b2486788c3a1cb2fa8ba77141f8949116afd5bf840d61e21c238e44` |
| key.json | `cfac85cbf2b604545989d6a6b9a088337786bb544e5738631d2c0e01c59b3370` |
| questions.jsonl, each request in the prompt | `e9a3d377f4a6746465d655c9c73396b73a5a6c4b3f6a4a39563b3e09def561fb` |
| lookup.json, the answers of `lookup` alone | `e631d45cd404acba251a8064e3453fd57c0c2c64b7eea555be77ddb6ab6f6c8b` |

- **Practice:** four public messages in wording A, 3,375 tokens read, 5 minutes 17 seconds with loading, at most 24.7 GB. Every answer was one JSON object with the four keys, and none had a thought. Its questions have the hash `2c1e05cd7305678a0925c18dd9830e2d82aada127a43dd774d79be6afcecda1f`.
- **The drawn catalog** has 200 machines, 615 revisions, 3,050 kits, 189 exceptions and 152 withdrawn kits. There are 11,010 solved cases and 32 requests.
- The scripts ran as published in commit b55847d1, and all 23 pinned files fit on Jupiter.

## After the test

**The test ran once, on 2026-12-27 from 16:19 to 16:45 ET. All 32 answers could be used. Nothing is marked yet.** These hashes were pushed before the marker ran.

| File | sha256 |
| --- | --- |
| answers.jsonl, Inkling's 32 answers | `2d6a0e4103dbe860c21f103d134cf49a4652bd9e33efe65dd7e1e8ccfc64e3c3` |
| reader.json, the kits that the program found from them | `e89a43be3aac023135feb5cf753d98c7a919d72c6e7954f64969ac9e41d6c954` |

- **Every answer ended, was one JSON object with the four keys, and named a machine that the catalog holds.** None had a thought.
- **Cost:** 27,609 tokens read and 1,180 steps written, in 25 minutes 39 seconds with loading, at most 30.7 GB of memory. The forecast was 28 to 33 minutes.
- The questions, the catalog, the key and `lookup`'s answers still have the hashes pushed before the test, on both machines.

## After the marker

**Inkling with the program got 29 of 32, one short of the stop at 30. `lookup` alone got 28. So the rule says go on: this screen doesn't drop the catalog, and it shows nothing for an adapter.** The marker ran once, at 16:46 ET, on the files whose hashes stand above.

| Who | Right of 32 | Whole pairs of 16 | Serial | Option | Machine | Job |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Inkling, then the program | 29 | 14 | 8 | 8 | 6 | 7 |
| `lookup` alone | 28 | 13 | 8 | 6 | 6 | 8 |

The last four columns count the right answers among the eight requests whose pair differs in that fact. Both were right on 27 requests, only Inkling with the program on 2, only `lookup` on 1, and neither on 2.

- **What is left for an adapter:** the best score on this draw is 29, by the reader with the program. The cheapest rival, the program alone, got 28. [The goal](../README.md#g4-specialization) calls two fewer right a match, so on these 32 a clear lead in quality needs all 32 right.
- **Luck decides between 29 and 30.** By the table above, a reader that is right 92% of the time gets 30 or more about half the time.
- **Cost:** 43 seconds a request for reading and writing, 12 side by side, and 48 with loading. Nine tenths of it is reading, mostly the prompt's 793 tokens, which are the same for every request. What reading them once and keeping them would save isn't measured.
- **Next by the rule:** a page for the arms where Inkling answers from looked-up passages, with fresh pairs. The 29 is this screen's result, and no paired score on those requests. New arms can only raise the bar that an adapter has to clear. So that page has to say first what would still be left for an adapter.
- **Decided afterwards, on 2026-12-27:** [that page](ARMS.md) stops at its headroom check. The catalog is closed as a decision on spending. The arms don't run and nothing is trained.

## Limits

- **The catalog and the wording are ours.** A stop or a pass speaks for this made-up task only.
- Wording B has four sentences for each trouble, and the pairs are new combinations of them.
- **One line of the prompt comes close to wording B by chance.** A solved message says "It has just one paper drawer", and one sentence of wording B says nearly that. It can only help Inkling, on the few requests that hold the sentence. It stays, because changing it would take someone who knows wording B.
- One prompt is tried, and nobody has tuned it with the model. Another might do better.
- 32 requests can't tell 28 from 31 with any safety.
