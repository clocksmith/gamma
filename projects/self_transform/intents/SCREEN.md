# Screen: does any cheap way already decide 30 of 32 customer messages as the labels do?

North-star link: [G4](../GOALS.md#g4-specialization) needs a skill that a weight change adds and that stock Inkling with cheap help doesn't have. This asks the cheap help first.
Headroom check: [the count](COUNT.md#after-the-count)'s best ordinary classifier got 280 of 320, which is 28 in 32. In the planning scenario of 300, training would win 2 more in 32.

**Up to six rivals decide the same 32 messages, the cheapest first. As soon as one gets 30 right, the idea stops. Nothing is trained.** The screen hasn't run yet.

**What it can't show:** how much an adapter would gain, or that there is room for one. Two messages in 32 are too few for that. If no rival gets 30, that is all we know, and it only earns a new decision. In the planning scenario an adapter would get about 30 itself.

## The rivals, in order

| | Rival | What decides |
| ---: | --- | --- |
| 1 to 3 | `nearest`, `five`, `svm` | [the count's](COUNT.md#the-rivals) three classifiers, fitted on the same 9,640 messages |
| 4 | `once` | stock Inkling at once, with the list of intents and five solved messages |
| 5 | `thought` | the same prompt, and Inkling may think first |
| 6 | `states` | a linear classifier on stock Inkling's states, fitted on the 9,640 |

**The thought comes before the classifier,** because it is much cheaper here: at most 76 minutes, against about 4 hours or more. Both come before any training.

**The 32 were set apart by the count.** Their labels haven't been shown. [The script](screen.py) takes only the split with the sha256 `4c595a910106c6b825c6bb6d4d55b06e0eb7f42fb2a646f9a5ba1a483eafa533`.

## What is frozen

**For `once` and `thought`**

- **[The prompt](prompt.txt)** lists all 77 intents with a number each, in label order. Then come five solved messages, and last the new one. Whitespace in messages is collapsed.
- **The five** are the nearest by the count's cosine, with its ties: first the nearer one, then label order, then the smaller place in the fitting part. The nearest stands last, next to the new message. All are different messages.
- **The answer** is greedy, at effort 0.2, with at most 8 tokens. It has to be one number from the list and nothing else. It isn't restricted to the five messages' intents.
- **Wrong without a second try:** an unfinished answer, a word beside the number, or a number outside the list.
- **A thought** may take 600 tokens. At the limit it is closed and Inkling has to answer. The page will say how many were cut. `once` opens the answer, so that no thought can start.

**For `states`**

- **Inkling reads each message alone,** at effort 0.2 and without the list. We keep its last state at the last token of the prompt, from which it would start its reply.
- **The classifier:** each state gets length 1, and the mean of the fitting states is taken out. A ridge regression maps them to one column for each intent, and the largest column wins.
- **The penalty** is 10, 1, 0.1 or 0.01 times the mean squared length of the centred states. The last 1,000 fitting messages choose it, and a tie goes to the larger one. Then the classifier is fitted once more on all 9,640.

**An author's note:** the prompt's author hasn't opened the set and has seen none of its messages.

## The rule

| Right of 32 | What follows |
| --- | --- |
| Any rival gets 30 or more | The idea stops, and the later rivals don't run |
| All six get 29 or fewer | No cheap way tried here reached 30. A decision on a next step follows, on its own page. No training starts from this screen |

**Every answer is hashed and pushed before it is marked.** For Inkling's rivals the marker also prints repairs and regressions against each free rival. A run that is cut has no result.

**How often luck decides,** if messages were independent:

| True share right | 97% | 93.75% | 90% | 87.5% | 85% |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chance of 30 or more | 93% | 68% | 37% | 22% | 12% |

So the SVM alone would stop the idea about one time in five, if 280 of 320 is its true rate. With six tries a stop by luck is likelier. How much depends on how often the rivals fail on the same messages.

## Cost

**These are estimates from other runs.** The set's messages have about 13 tokens on average, by the count's totals.

| | Read once | Read alone | Written | Minutes, with loading |
| --- | ---: | ---: | ---: | ---: |
| `nearest`, `five`, `svm` | 0 | 0 | 0 | under 1 |
| `once` | about 750 | about 4,600 | about 130 | 16 to 20 |
| `thought` | about 750 | about 4,600 | at most 19,400 | 16 to 76 |
| `states`, ten runs | 0 | about 285,000 | 0 | about 240 to 290 |

- **The common opening is read once and kept.** The rest of each prompt is then read one token at a time, 12 prompts side by side, by [the reader for shared openings](../lora_function/shared.py). Such a step costs as much as a written token: 0.118 seconds in [the kits screen](../kits/SCREEN.md#after-the-marker), and up to 0.172 in earlier runs.
- **Reading in one piece costs 0.045 to 0.055 seconds a token.** `states` reads only that way. For messages this short the rate isn't measured, and it may be higher. Practice will show it.
- **`states` pays nearly all of its cost once, for the fit.** One pass of training on the same 9,640 would take about 8.6 hours at the 3.2 seconds a row of [an earlier LoRA](../kits/ARMS.md#what-an-adapter-could-still-win).
- **Charged:** every token that Inkling reads or writes for a rival, also the reads for the fit. Loading and the reader's own checks count as time.
- **Limits:** 45 minutes for `once`, 120 for `thought`, 90 for each of the ten runs of `states`. About 36 GB of memory is projected, with a hard cap of 50 GB. A run starts only with 80 GB available and stops itself under 30 GB.

## Order

1. The reviewer reads this page and its scripts, and the host pushes them.
2. **Practice on [made-up messages](made_up.py) to a library:** four questions for `once` and `thought`, and 40 messages for `states`. It shows whether the answers have the right form, and what the steps cost. Only a fault of form may change the prompt, once, and practice is then repeated once. A wrong intent changes nothing. After this the prompt is frozen.
3. `prepare` writes the questions and the free rivals' answers. Their hashes are pushed, and the free rivals are marked.
4. `once` runs, its hashes are pushed, and it is marked. Then `thought` the same way, then `states`. Each one starts only if none before it got 30.

## Limits

- **The marks are agreement with the published labels,** [and nothing more](COUNT.md#the-messages).
- **32 messages can't tell 28 from 30 with any safety.**
- **One prompt, one cap and one kind of classifier are tried.** Others might do better.
- **The set is public.** Stock Inkling may have met it in training. That would help rivals 4 to 6, and an adapter as well.
- **`states` reads the bare message.** A prompt with the list of intents might give better states and wasn't chosen, to keep the reads short.

## How to run it

    python3 screen.py practice PRACTICE
    python3 screen.py prepare PARTS.json OUT
    python3 screen.py mark PARTS.json OUT
    ./intent_read.sh read once NAME OUT/questions.jsonl
    python3 screen.py find OUT once NAME
    python3 screen.py mark PARTS.json OUT once
    ./intent_read.sh read states NAME-0 OUT/states-0.jsonl      and so on, one run for each file
    python3 screen.py fit PARTS.json OUT NAME-0 NAME-1 ...

`practice` and `prepare` need scikit-learn 1.6.1, and `fit` needs numpy. `intent_read.sh count` counts a file's tokens without the model, and has to pass on every file before a run. [INTENT-PINS.sha256](INTENT-PINS.sha256) names the reader's files. The scripts print hashes and counts, and no message, number or label of the 32. [The tests](test_screen.py) use made-up messages and a made-up reader.
