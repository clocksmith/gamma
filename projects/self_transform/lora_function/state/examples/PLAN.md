North-star link: G4 replaces a working LoRA with a compact change written into Inkling's stored weights, and [GOALS.md](../../../README.md#project-goals) adds that "Examples in the prompt must not already give the skill". We have not tried that on this skill. The [fresh test](../fresh/PLAN.md) names it as one of the two things G4's first result still needs.
Headroom check: on 36 open questions stock took 15,787 decode steps and #3 8,910, about 248 a question. The thoughts shown below take 47 to 123 tokens each when code writes them and 205 to 245 when #3 does. **If stock copies them and stays right, it beats both #3 and the file, and this skill cannot carry G4's first result.**

# Do solved questions in the prompt already give the skill?

**Frozen before the fresh test's key was opened.** The prompts were made before anyone read an answer from that test. Which of them are used is chosen on open questions, by a rule fixed here.

**What #3's author says it learned.** "The saving is shorter writing of each step." That is a style, and a style is what examples can show. So this is the rival most likely to end the claim.

**The examples.** [examples.py](examples.py) draws three questions with the #3 author's generator, in the same held-out wording as the test, at public seed 20261223. Their answers depend on 4, 8 and 10 of the 12 steps. They are shown as earlier turns of the same chat, rendered exactly as the [model's own chat template](https://huggingface.co/thinkingmachines/Inkling-2-Mini/blob/fcd43a4241eb71e9f56f5f4d4bb125438cc613d9/chat_template.jinja) renders it. None is one of the questions asked. There are five styles. In the first four, code writes the thoughts from the true counts:

| Style | What the model's earlier turns show | Tokens added |
| --- | --- | ---: |
| `answers` | the answer alone | 738 |
| `steps` | a thought with the new count of each bin that a step changes, then the answer | 1,093 |
| `slice` | a thought that names the steps that matter and follows only the bin that decides the answer, then the answer | 993 |
| `one` | as `steps`, for the third question only | 383 |
| `taught` | #3's own thoughts and answers, on three other questions | 1,412 |

`one` is here because 20 of the model's 24 layers see only the latest 1,024 positions. With three examples, the line that sets the effort and part of the first example fall outside them. With one they mostly do not.

`taught` is the closest thing to showing stock the skill itself. Its three questions are from the open draw, past the 36 used below, and depend on 4, 8 and 10 steps. Its prompts hold #3's thought text, so like that text they are not published. Their hashes are.

For the first example, `steps` shows

```
elm 15, flint 24, hazel 9, larch 26
1. elm 12, larch 29
2. elm 19
...
12. elm 30
elm 30
```

and `slice` shows

```
Steps that matter for elm: 3, 5, 8, 12
flint 24
3. flint 19
5. elm 19
8. elm 25
12. elm 30
```

**The runs.** [bins.py](../../bins.py), pinned and unchanged, asks stock at level 0.1 with 64 answer tokens, greedy. The window grows by exactly the tokens the examples add, so a thought has the same room as in every other arm.

1. **Long prompts first.** Most of these prompts run past 1,024 positions, where no earlier bin run read a whole prompt at once. [long_check.py](long_check.py) reads one `taught` and one `steps` prompt with the cache and without it, both past 1,024 before the first token is read alone. The outputs must agree to within 0.01 and pick the same tokens at 41 positions. If they do not, no arm with examples counts, and the reader is fixed first. This checks the cache. The rule for what a layer sees past 1,024 is shared by both readers and was checked by reading it against the checkpoint's manifest.
2. **Choose the styles.** Each style answers the first 36 open questions of [stage 2](../PLAN.md), whose key is already open. **Every style that could match the file goes on:** each one at most 2 net losses behind stock's locked replies that takes at most a tenth more steps than `k512b4`'s 9,019 there. If there is none, the nearest goes on alone: the close one with the fewest steps, or if none is close, the one with the most right. `read.py choose` prints the choice and one digest over these runs, which is published before step 3 is locked.
3. **Test them once.** Only if the fresh test's stage 1 says `qualify`. Each chosen style, and no other, answers the fresh test's 120 questions. `k512b4`, #3 and stock keep their stage 1 replies.

**The rule, the same as for the [cuts of equal size](../even/PLAN.md).** The file beats a style if either holds:

- stock with those examples is more than 3 net losses behind stock without them;
- the file takes fewer steps, in total and with the middle 95% of the mean gap a question below zero over 10,000 resamples of the 20 sets, and is at most 3 net losses behind stock with those examples.

**Examples do not already give the skill only if the file beats every chosen style.** One that ties with it or beats it is enough to say that they do.

**Locked first.** `read.py lock` holds the runs to this plan without the key and prints one digest, which is published before any of them is read. [read.py](read.py) works out the choice again from the published open runs. It refuses a missing style, and any run whose receipt names other prompts, another window, other settings or other weights, or whose prompts are not stock's with the examples added, by length. A receipt does not name every module that the runner loads. The launcher checks those against EXAMPLES.sha256.

## Outcomes

- **Examples do not give the skill:** the last test that the fresh plan asks for is done. If all six of that plan's checks hold too, G4's first result then waits only for two independent reviewers.
- **They do:** G4's first result is not claimed on this skill, whatever the fresh test says. If that test holds, the file is still a compact, exact stand-in for #3, and that is how it is reported. The next step is a skill that a prompt cannot give, and it goes to the owner.

**Why steps decide.** Steps leave out the cost of reading the examples, which favours them. That is right, since a server can read a fixed opening once and keep it. The result also gives the prompt tokens and the seconds spent reading and writing.

**Limits.** At most three examples, one draw of them and five styles. A better prompt may exist, so a pass says that these did not give the skill, not that none could. An instruction without examples was tried before: `stock-brief`, which saved 6% to 8% of stock's steps. One skill, one wording and one level of effort.

**Runs.** EXAMPLES.sha256 pins every input. Those it shares with the fresh test have the same hashes. [examples.sh](examples.sh) waits for more than 64,000,000 kB of free memory, then checks them. No reading uses seconds, so these runs may share the machine. A process that dies from an outside cause is run again unchanged in a new folder, and the result says so. A stop by one of the worker's own checks is a result.
