# Screen: does any cheap way already decide 30 of 32 customer messages as the labels do?

North-star link: [G4](../README.md#g4-specialization) needs a skill that a weight change adds and that stock Inkling with cheap help doesn't have. This asks the cheap help first.
Headroom check: [the count](COUNT.md#after-the-count)'s best ordinary classifier got 280 of 320, which is 28 in 32. In the planning scenario of 300, training would win 2 more in 32.

**Up to seven tries at the same 32 messages, the cheap ones first. As soon as one gets 30 right, the idea stops. Nothing is trained.** [All six that ran are marked](#after-the-last-mark): 27, 29, 28, 27, 27 and 19. None got 30. The full classifier wasn't bought, by a rule fixed before the last mark, so the screen ends with it untested.

**What it can't show:** how much an adapter would gain, or that there is room for one. Two messages in 32 are too few for that. If no rival gets 30, that is all we know, and it only earns a new decision. In the planning scenario an adapter would get about 30 itself.

## The rivals, in order

| | Rival | What decides |
| ---: | --- | --- |
| 1 to 3 | `nearest`, `five`, `svm` | [the count's](COUNT.md#the-rivals) three classifiers, fitted on the same 9,640 messages |
| 4 | `once` | stock Inkling at once, with the list of intents and five solved messages |
| 5 | `thought` | the same prompt, and Inkling may think first |
| 6 | `reduced` | a linear classifier on stock Inkling's states, fitted on the first 1,968 of the 9,640 |
| 7 | `full` | the same classifier, fitted on all 9,640 |

**The thought comes before the full classifier,** because it takes at most 76 minutes, against about 4 hours or more. The reduced fit may cost no more than a long thought. The reviewer put it after the thought. All of them come before any training.

**The reduced fit is there to save hours.** If it gets 30, the other eight runs aren't bought. If not, its two runs are used again unchanged, and no message is read twice. It is also one more chance to stop, so a stop by luck gets likelier.

**The 32 were set apart by the count.** Their labels haven't been shown. [The script](screen.py) takes only the split with the sha256 `4c595a910106c6b825c6bb6d4d55b06e0eb7f42fb2a646f9a5ba1a483eafa533`.

## What is frozen

**For `once` and `thought`**

- **[The prompt](prompt.txt)** lists all 77 intents with a number each, in label order. Then come five solved messages, and last the new one. Whitespace in messages is collapsed.
- **The five** are the nearest by the count's cosine, with its ties: first the nearer one, then label order, then the smaller place in the fitting part. The nearest stands last, next to the new message. All are different messages.
- **The answer** is greedy, at effort 0.2, with at most 8 tokens. It has to be one number from the list and nothing else. It isn't restricted to the five messages' intents.
- **Wrong without a second try:** an unfinished answer, a word beside the number, or a number outside the list.
- **A thought** may take 600 tokens. At the limit it is closed and Inkling has to answer. The page will say how many were cut. A thought that is closed at the cap measures a capped thought only. `once` opens the answer, so that no thought can start.

**For `reduced` and `full`**

- **Inkling reads each message alone,** at effort 0.2 and without the list. We keep its last state at the last token of the prompt, from which it would start its reply.
- **The classifier:** each state gets length 1, and the mean of the fitting states is taken out. A ridge regression maps them to one column for each intent, and the largest column wins.
- **The penalty** is 10, 1, 0.1 or 0.01 times the mean squared length of the centred states. The last 400 of the 1,968 choose it for `reduced`, and the last 1,000 of the 9,640 for `full`. A tie goes to the larger penalty. Then the classifier is fitted once more on all 1,968, or all 9,640.
- **An intent that the 1,968 lack** can't be chosen by `reduced`. The script prints how many intents they hold.

**An author's note:** the prompt's author hasn't opened the set and has seen none of its messages.

## The rule

| Right of 32 | What follows |
| --- | --- |
| Any rival gets 30 or more | The idea stops, and the later rivals don't run |
| The first six get 29 or fewer | The host decides whether the hours for `full` are spent. If they aren't, the full classifier is recorded as untested, and nothing advances to training |
| All seven get 29 or fewer | No cheap way tried here reached 30. A decision on a next step follows, on its own page. No training starts from this screen |

**Every answer is hashed and pushed before it is marked.** For Inkling's rivals the marker also prints repairs and regressions against each free rival. A run that is cut has no result.

**How often luck decides,** if messages were independent:

| True share right | 97% | 93.75% | 90% | 87.5% | 85% |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chance of 30 or more | 93% | 68% | 37% | 22% | 12% |

So the SVM alone would stop the idea about one time in five, if 280 of 320 is its true rate. With seven tries a stop by luck is likelier. How much depends on how often the rivals fail on the same messages.

## Cost

**These are estimates from other runs.** The set's messages have about 13 tokens on average, by the count's totals.

| | Read once | Read alone | Written | Minutes, with loading |
| --- | ---: | ---: | ---: | ---: |
| `nearest`, `five`, `svm` | 0 | 0 | 0 | under 1 |
| `once` | about 750 | about 4,600 | about 130 | 16 to 20 |
| `thought` | about 750 | about 4,600 | at most 19,400 | 16 to 76 |
| `reduced`, two runs | 0 | about 59,000 | 0 | about 50 to 60 |
| `full`, eight more runs | 0 | about 226,000 | 0 | about 190 to 230 |

- **The common opening is read once and kept.** The rest of each prompt is then read one token at a time, 12 prompts side by side, by [the reader for shared openings](../lora_function/shared.py). Such a step costs as much as a written token: 0.118 seconds in [the kits screen](../kits/SCREEN.md#after-the-marker), and up to 0.172 in earlier runs.
- **Reading in one piece costs 0.045 to 0.055 seconds a token.** The classifiers read only that way. For messages this short the rate isn't measured, and it may be higher. Practice will show it.
- **The classifiers pay nearly all of their cost once, for the fit.** One pass of training on the same 9,640 would take about 8.6 hours at the 3.2 seconds a row of [an earlier LoRA](../kits/ARMS.md#what-an-adapter-could-still-win).
- **Charged:** every token that Inkling reads or writes for a rival, also the reads for the fit. Loading and the reader's own checks count as time.
- **Limits:** 45 minutes for `once`, 120 for `thought`, 90 for each of the ten runs over states. About 36 GB of memory is projected, with a hard cap of 50 GB. A run starts only with 80 GB available and stops itself under 30 GB.

## Order

1. The reviewer reads this page and its scripts, and the host pushes them.
2. **Practice on [made-up messages](made_up.py) to a library:** four questions for `once` and `thought`, and 40 messages for the classifiers' states. It shows whether the answers have the right form, and what the steps cost. Only a fault of form may change the prompt, once, and practice is then repeated once. A wrong intent changes nothing. After this the prompt is frozen.
3. `prepare` writes the questions and the free rivals' answers. Their hashes are pushed, and the free rivals are marked.
4. `once` runs, its hashes are pushed, and it is marked. Then `thought` the same way, then `reduced`. Each one starts only if none before it got 30. `full` also needs the host's decision.

## After practice and the questions

**Practice ran on 2026-12-27 from 17:33 to 17:44 ET, on made-up messages. Every answer had the right form, so the prompt stays as it was and is frozen. Nothing is marked yet.** The hashes below were pushed before any mark.

- **`once` and `thought`:** four questions each. Inkling answered all eight with one number alone. It thought before all four of `thought`, 88 tokens on average, and no thought reached the cap.
- **States:** 40 messages gave 40 different states of 2,304 numbers each.
- **Rates:** beside the shared opening a token took 0.118 seconds in `once` and 0.130 in `thought`, read or written. A short message read in one piece took 0.048 seconds a token, which is 1.2 seconds a message.
- **So the classifiers read for less than estimated:** about 41 minutes for `reduced`, and about 2 hours 35 minutes for the other eight runs.
- **Memory:** at most 27.9 GB.

| File | sha256 |
| --- | --- |
| questions.jsonl, the 32 questions for `once` and `thought` | `9b931dc04d99a31f561c4bcbe304d7a756faf3b5efab01d9ebb273f79e900d2d` |
| nearest.json, its 32 answers | `6204f4f79bb0ba56d46415d73e0f902207cce76e0fd607429d788a867c05269f` |
| five.json | `2b4194da4ffd7033dfc369c6e94116fa4027c8409e948eb5dc5f66be77c65773` |
| svm.json | `bc2f7a53fdd00b8e33b2014c8a2e4bc8bdea5093fe9634e93865ecabe0f01c82` |
| states-0.jsonl, the 32 and the first 968 fitting messages | `039fbda18e019f01b44309d7d86792631ee2e5397029fc2f8e80c1e37c99fc3d` |
| states-1.jsonl | `0244cc491eca17bce15be418e933bdc0f15c0eae8ed70686ef3f9f723ff6e698` |
| states-2.jsonl | `5d0bbfda1fbca3af9cf4396b555af49ec789a82b1514add8112ac7c14259fc0e` |
| states-3.jsonl | `2f5fcf506bc84131508fdce91fedd660d12c14e444b9358bd7760c35d59c3c2f` |
| states-4.jsonl | `ed97ffe5b95fa524abcf3510740b8c0b2b66db2be2ff508c85f860f53c20b4f1` |
| states-5.jsonl | `53befb7b99f894fd76530b0ee48ed6396a6d29c3d29f0ef944853a763532681c` |
| states-6.jsonl | `091449dc08f1de049c1d1b7242b4ddd25dd555c6bed7e400ee80dc44140c5357` |
| states-7.jsonl | `9a43942f0b42c9142127d5fdc1825f9567770920ec6af753dc5efb13dcd9f485` |
| states-8.jsonl | `fa6025996fc03a6ed16bb0af20f6910ac02ac29331897aff6c4fd26d0bab2916` |
| states-9.jsonl | `1444bb374c25e8073167469a8af3e44d228f5699ae2767e24c8031e60dade63b` |

## After `once` ran

**Stock Inkling at once ran on 2026-12-27 from 17:45 to 17:57 ET. All 32 answers could be used. They aren't marked yet.** These hashes were pushed before the marker ran on them.

| File | sha256 |
| --- | --- |
| answers.jsonl, Inkling's 32 answers | `1ea48968ec74788680ad21a94900dc849627c9fa0d455bd1f61c6f5745622155` |
| once.json, the intents read from them | `3378d14a0d29017591f410146947da04f5ce4159eb22833b7df87ab6b175a464` |

- **Every answer was one number from the list and nothing else.** None had a thought.
- **Cost:** 700 tokens read once, 4,319 read beside them and 64 written, in 11 minutes 45 seconds with loading. That is 14.2 seconds a question without loading, and at most 38.2 GB of memory.
- The questions still have the hash pushed before, on both machines.

## After the first marks

**The three free rivals got 27, 29 and 28 of 32, and stock Inkling at once got 27. None reached 30, so the screen goes on with the thought.** Each marker ran once, on files whose hashes stand above.

| Rival | Right of 32 |
| --- | ---: |
| `nearest` | 27 |
| `five` | 29 |
| `svm` | 28 |
| `once` | 27 |

- **Against each free rival, `once` repaired one answer.** It lost one that `nearest` had right, three that `five` had right and two that the SVM had right.
- **For each message, Inkling saw the same five solved messages that voted in `five`.** Their plurality, with ties going to the nearest, got 29 of 32. Inkling with those five and all 77 intents got 27.
- **Nothing here is about an adapter.** The best so far is 29, and 32 messages can't tell 27 from 29 with any safety.

## After `thought` ran

**Stock Inkling with a thought ran on 2026-12-27 from 17:58 to 18:21 ET. All 32 answers could be used. They aren't marked yet.** These hashes were pushed before the marker ran on them.

| File | sha256 |
| --- | --- |
| answers.jsonl, Inkling's 32 thoughts and answers | `52b2322d002d98406a7a76089c58742cec23dd28931e1df2b7b1d52468f3bba5` |
| thought.json, the intents read from them | `35598f40436650eb2321bff51abf5153c6a7f1abe01f96b8f23c18125c174cef` |

- **Inkling thought before every answer,** 133 tokens on average. No thought reached the cap of 600, so none was cut.
- **Every answer was one number from the list.**
- **Cost:** 700 tokens read once, 4,319 read beside them and 4,404 written, in 22 minutes 41 seconds with loading. That is 34.8 seconds a question without loading, and at most 38.3 GB of memory.
- The questions still have the hash pushed before, on both machines.

## After the mark of the thought

**Stock Inkling with a thought got 27 of 32, the same as at once. No rival has reached 30, so the reduced fit of the classifier on states runs next.** The marker ran once, on the file whose hash stands above.

| Rival | Right of 32 |
| --- | ---: |
| `nearest` | 27 |
| `five` | 29 |
| `svm` | 28 |
| `once` | 27 |
| `thought` | 27 |

- **The thought changed one of the 32 answers,** and the mark stayed at 27.
- **Against the free rivals the counts are those of `once`:** one repair against each, and one, three and two losses.
- **A question took 34.8 seconds with a thought, against 14.2 at once.** Loading isn't counted in either.
- **No thought was cut,** so this is the mark of a whole thought and not of a capped one. The longest thought took 479 tokens, under the cap of 600.
- **The one changed answer went from a wrong intent to another wrong one.** So `once` and `thought` missed the same five messages.

## The rule for `full`, fixed before `reduced` is marked

**If `reduced` gets 29 or fewer, the other eight runs aren't bought. `full` is then recorded as untested, and nothing advances to training.** At 30 or more the idea stops, as before. The host fixed this on 2026-12-27 at 18:28 ET, while the two runs for `reduced` were reading and before any of their states was fitted or marked.

- **The hours couldn't change the next step.** If `full` got 30, the idea would stop, which is also where it ends when the runs aren't bought. A `full` under 30 would matter only if a training trial followed.
- **A training trial wouldn't be funded on what is known:**
  - [The set's own paper](https://arxiv.org/abs/2003.04807) reports 93.36% on its test set for a classifier on two fixed sentence encoders, and 93.66% for a fully tuned BERT (its table 3). The scenario for an adapter here was 300 of 320, which is 93.75%.
  - [An earlier study here](../inkling_warp_v11/route/README.md) put a classifier on stock's states above every LoRA on another set of intents: 998 of 1,024 against 981 for the best.
  - One pass of training over the 9,640 would take about 8.6 hours. The eight runs would read for about 3.2 hours before that, at the 1.5 seconds a message of the first run.
- **These 32 messages couldn't show the room either.** A rival that is right 91 times in 100 gets 30 of 32 in 44 of 100 draws.
- **`reduced` also counts, for each of its four penalties, how many of 400 held-back fitting messages a fit on the other 1,568 gets right.** All four counts will stand on this page. They rest on more messages than the 32. The highest one chose the penalty, so it may flatter the classifier by an unknown amount, and none of them is a mark of the fit on all 1,968.
- **Two cheap rivals stay untested:** the full classifier, and a classifier on fixed sentence encoders like the paper's. The second needs a download, which only the owner allows.
- **What this rule doesn't show:** that an adapter couldn't learn these intents, or that the full classifier would have reached 30.

## After the two runs for `reduced`

**The two runs read the 32 messages and the first 1,968 solved ones on 2026-12-27, from 18:21 to 19:11 ET, and the classifier was fitted at 19:42. Its 32 answers aren't marked yet.** These hashes were pushed before the marker ran on them.

| File | sha256 |
| --- | --- |
| Run over states-0.jsonl: receipt.json | `df482d65b790ebdce9743e132a8449c2698ea9869be483ce13be2ee9d313cf9a` |
| Run over states-0.jsonl: states.npy | `5efa4a27d9b5fccc2d381f924eeeed39119ddeef486fcb2ea0575ee764caf373` |
| Run over states-1.jsonl: receipt.json | `c7c27c29070cd290f57f8f71b8b73f7dc28242a58532220a42920b08c9436bad` |
| Run over states-1.jsonl: states.npy | `d56d30897eb76f9169c86b745cb994167a172828884ff4fd563e9ed8759bb5c5` |
| reduced.json, the classifier's 32 answers | `6fed11dc64234368c4f6edabe073d009bbaeaf9293b36cc553a9e8be8b843f1b` |

- **The 1,968 fitting messages hold all 77 intents.**
- **The four counts on 400 held-back fitting messages,** each from a fit on the other 1,568:

  | Penalty | Right of 400 |
  | ---: | ---: |
  | 10 | 170 |
  | 1 | 227 |
  | 0.1 | 249 |
  | 0.01 | 235 |

  The highest count chose the penalty 0.1, so it may flatter the classifier by an unknown amount. None of them is a mark of the fit on all 1,968.
- **Cost:** 61,106 tokens read in 2,860 seconds, which is 1.43 seconds a message. With loading, the two runs took 24 minutes 31 seconds and 24 minutes 46 seconds.
- Both files of messages still have the hashes pushed before, on both machines.

## After the last mark

**The reduced classifier on stock Inkling's states got 19 of 32. No rival reached 30, and by [the rule fixed before](#the-rule-for-full-fixed-before-reduced-is-marked) the other eight runs aren't bought. The screen ends here: the full classifier is untested, and nothing advances to training.** The marker ran once, on the file whose hash stands above.

| Rival | Right of 32 |
| --- | ---: |
| `nearest` | 27 |
| `five` | 29 |
| `svm` | 28 |
| `once` | 27 |
| `thought` | 27 |
| `reduced` | 19 |
| `full` | not run |

- **Against the free rivals `reduced` lost far more than it repaired:** 1 repair and 9 losses against `nearest`, 1 and 11 against `five`, 2 and 11 against the SVM.
- **Its mark fits its count on fitting messages.** It got 249 of the 400 held back, which is 62%, and 19 of 32 is 59%.
- **It learned from 1,968 solved messages, and the free rivals from 9,640.** So its mark doesn't say how the full classifier would do.
- **What the screen showed:** no cheap way tried here decides 30 of these 32 messages as the labels do. The best is the plurality of the five nearest solved messages, at 29. Stock Inkling with those five and the list of intents got 27, with or without a thought.
- **What it didn't show:** whether an adapter could learn these intents. [Two cheap rivals stay untested](../NOT_RUN.md#g4-the-full-classifier-on-inklings-states), the full classifier and a classifier on fixed sentence encoders. The set's paper puts the second at 93.36%, which is why no training is funded.
- **Time on the processor:** the four runs with the model took 84 minutes together, and practice 11 more.

[The audit that followed](../lora_function/AUDIT-4.md) looks at all six G4 candidates.

## Limits

- **The marks are agreement with the published labels,** [and nothing more](COUNT.md#the-messages).
- **32 messages can't tell 28 from 30 with any safety.**
- **One prompt, one cap and one kind of classifier are tried.** Others might do better.
- **The set is public.** Stock Inkling may have met it in training. That would help rivals 4 to 7, and an adapter as well.
- **The classifiers' states come from the bare message.** A prompt with the list of intents might give better states and wasn't chosen, to keep the reads short.

## How to run it

    python3 screen.py practice PRACTICE
    python3 screen.py prepare PARTS.json OUT
    python3 screen.py mark PARTS.json OUT
    ./intent_read.sh read once NAME OUT/questions.jsonl
    python3 screen.py find OUT once NAME
    python3 screen.py mark PARTS.json OUT once
    ./intent_read.sh read states NAME-0 OUT/states-0.jsonl      one run for each file, 0 and 1 first
    python3 screen.py reduced PARTS.json OUT NAME-0 NAME-1
    python3 screen.py full PARTS.json OUT NAME-0 NAME-1 ... NAME-9

`practice` and `prepare` need scikit-learn 1.6.1. `reduced` and `full` need numpy. `intent_read.sh count` counts a file's tokens without the model, and has to pass on every file before a run. [INTENT-PINS.sha256](INTENT-PINS.sha256) names the reader's files. The scripts print hashes and counts, and no message, number or label of the 32. [The tests](test_screen.py) use made-up messages and a made-up reader.
