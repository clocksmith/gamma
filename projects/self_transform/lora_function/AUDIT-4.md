# Fourth regime audit for G4: six candidates, and none reached G4's own question

**G4 has no qualified skill and no candidate that is worth paying for now. It stays open.** [G4's hypothesis](../README.md#g4-specialization) says that a reversible change of stored weights holds a skill better than an ordinary adapter. The last six candidates never compared the two. All of them stopped at the gate before it: is there room above stock Inkling and cheap help? This doesn't show that G4 can't be reached.

| Candidate | What closed or stopped it |
| --- | --- |
| [SQL](quick/sql/cost/RESULT.md) | Three fixed examples in the prompt got as many right for the same price |
| [Odd-one-out](../odd_one_out/lora/RESULT.md) | A thought: 219 of 236, the LoRA 204 |
| [Rhyming verse](../verse/lora/RESULT.md) | A thought: 14 of 23, the LoRA 2 of 24 |
| [A shop's rulebook](../house_rules/RESULT.md) | A thought got 31 of 32 and a program 29, the LoRA 9 |
| [Repair kits](../kits/ARMS.md) | A program behind stock Inkling got 29 of 32. Closed as a decision on spending |
| [Customer messages](../intents/SCREEN.md) | Ordinary classifiers got up to 29 of 32, stock Inkling 27, and a classifier on stock's states from 1,968 solved messages got 19. No training is funded |

## The blind spot

- **We pick work with a short answer that code can mark.** That is also the work that a table, a program or a classifier can do.
- **The last two met a stricter bar than G4's own table.** That table names stock, prompts, ordinary LoRAs of equal size and unmerged adapters. Programs and classifiers come from [the intent](../INTENT.md#north-star): "If a simpler method wins at full cost, use it." The written gate stays as it is.
- **The owner's new regime hasn't been tried.** Since 2026-12-27 it allows reversible changes that aren't LoRAs, and adapters over attention and MLP, or distilled from thoughts. Nothing of either kind has been trained since.

## Two earlier studies that did compare them

**[Requests to 64 destinations](../inkling_warp_v11/route/README.md):** a reversible change of Inkling's output rows beat the LoRAs of its size and tied an outside classifier.

| Way | Bytes | Right of 1,024 |
| --- | ---: | ---: |
| Reversible change inside Inkling | 18,496 | 994 |
| Classifier beside Inkling | 18,496 | 994 |
| [Best LoRA of about that size](../inkling_warp_v11/bithead/README.md#which-advantage-held-up), on the output rows only | 17,944 | 873 |

- **The tie is built in.** A change of the output rows is itself a classifier on Inkling's last states.
- **On bank customers' messages such a classifier is weak so far.** Fitted on 1,968 solved messages it got [19 of 32](../intents/SCREEN.md#after-the-last-mark), where ordinary classifiers that learned from 9,640 got 27 to 29. The sealed panel below was drawn separately from the same training file.
- **It didn't count as a skill** because of that tie. The requests were also public development ones, and no LoRA deeper inside the model was compared.

**[State tracking](state/even/RESULT.md):** a small file written into the weights kept a public LoRA's skill, and an ordinary cut of that LoRA did as well.

| Way | Bytes | Right of 120 | Steps written |
| --- | ---: | ---: | ---: |
| Stock Inkling with a thought | | 119 | 50,494 |
| Our file, undone exactly | 524,160 | 118 | 29,455 |
| Ordinary low-rank cut, undone exactly | 484,264 | 119 | 29,050 |

- **It didn't count** because our file missed [its frozen bar](state/fresh/RESULT.md) by one answer and tied the ordinary cut.
- **A prompt gives most of it.** On 36 open questions, [three solved examples](state/examples/RESULT.md) gave stock 89% of our file's saving in steps.

## What a next candidate needs before any model runs

1. **Knowledge that doesn't fit in a prompt.**
2. **A reason why a change inside Inkling buys something that the same map outside it doesn't.** One label for each request gives no such reason. Written text that depends on the knowledge might.
3. **Its cheap rivals counted first:** looked-up passages with stock Inkling, and a program.

## The nearest candidate

**We know of no candidate that meets all three points. The nearest is rhyming verse to order, with an adapter that keeps a short worked thought. It misses point 1.** Two of us named it, each alone.

| Way | Right | Tokens written for each poem |
| --- | ---: | ---: |
| [Stock with a thought](../verse/RESULT.md) | 14 of 23 | about 950 |
| [`retry`](../verse/lora/RESULT.md): up to three more tries after the marker's message | 5 of 24 | 203 |
| Two examples in the prompt | 2 of 24 | 52 |
| The LoRA that answered at once | 2 of 24 | 52 |
| [`ends`](../verse/RESULT.md): the end words listed first, with two examples | 0 of 12 | 439 |

- **The room** is 9 poems between the thought and the best cheap way.
- **Why it misses point 1:** the order fits in a prompt, and stock already knows how the words sound. It needs a long thought to use that.
- **A cheap rival is untried:** [a program with the pronouncing dictionary](../NOT_RUN.md#g4-a-dictionary-program-for-rhyming-verse) that gives stock the end words.
- **The lessons could be cheap.** A program can derive a short plan, with end words, sounds and syllable counts, from each of the 197 checked poems that the closed LoRA learned from.
- **The marker judges form only.** Whether a poem is good is for a person to say.

## A choice of three for the owner

**The owner answered the same evening, in their own words and not with one of the three.** They typed this in another session, and the host read it there:

> T1 is similar, but closer to a usable software result. Its reversible weight transforms are real; the missing proof is that they improve actual tasks over simpler baselines. The latest thought screen tied ordinary inference at 27/32 while taking over twice as long.
>
> I'd stop searching for marginal benchmark wins. Finish the frozen reduced-fit result, then focus on one actual Inkling 2 use case: dynamically specialize a running model, improve held-out tasks, and undo the transform exactly. If a tiny external classifier or LoRA wins on quality, cost and latency, retire that candidate.

- **The reduced fit was already finished:** [19 of 32](../intents/SCREEN.md#after-the-last-mark).
- **The search for a candidate against the three points above ends,** and so do screens of the last six's kind.
- **The next step is to choose that one use case.** Its plan will name the held-out tasks, the three measures and the rule that retires it.
- **A first stage ran the same evening, and it tested the form, not a skill.** [The state-tracking cut written into the weights](state/beside/RESULT.md) didn't lead the same file kept beside them by the 5% that the rule asked for. By our reading of the owner's rule that form of the cut is retired, on that runner and at that session length. None of our candidates has shown all three parts of the use case against a simpler baseline.
- **The words open no sealed file.** The panel below stays closed.

The menu stands below as it was put. The prices are estimates from measured rates.

| Choice | Next test | Price |
| --- | --- | --- |
| **Count** a reversible change that beats the adapters of its size when an outside tool of the same size ties it | [The transfer panel](../inkling_warp_v11/route/PUBLIC.md) that the first study sealed: 1,792 customer messages, by [that study's own plan](../inkling_warp_v11/route/PLAN.md#limits-on-conclusions) | About 45 minutes of reading for one pass at 1.5 seconds a message. Both of that study's changes, each read once and replayed once, come to about 141. A loader for these messages and the fits come on top |
| **Allow** one adapter that shortens the thought on verse, though verse fits in a prompt | The dictionary program on 24 orders. Training follows only if it gets 13 or fewer right | About 30 to 60 minutes for the program, then about 65 to 90 for training, attention only |
| **Neither** | None. G4 waits for a candidate that meets the three points | Nothing |

**Whether each first test can start,** checked on 2026-12-27 without a model:

- **The first can't start yet, because the record doesn't settle which gate governs it.** [That study's plan](../inkling_warp_v11/route/PLAN.md#limits-on-conclusions) permits the transfer for a narrow claim once a joint winner has exact reversal and unchanged unrestricted winners. By the published result both changes passed that. [Its notes](../inkling_warp_v11/route/REPLAY.md) then say: "The transfer corpus stays closed under the owner's four-task confirmation gate." [A later plan](../inkling_warp_v11/phase_head/PLAN.md) says that the two gates "remain separate". We keep the panel closed until we resolve which gate governs this transfer.
  - **The committed file exists.** It was found afterwards with the published size and hash, and it wasn't opened.
  - **Our screen used the same training file, so the panel isn't untouched by our work.** [Our split](../intents/COUNT.md#after-the-count) left 363 of that file's 10,003 messages outside the 9,640 that our free classifiers learned from. So at least 1,429 of the panel's 1,792 requests are among those 9,640. The decision to open the panel would now be informed by classifier scores on the same source. We don't know which panel requests, if any, were marked in our screen, or how those classifiers score on the panel. We neither ran nor tuned the transfer method here.
- **The second could start if chosen.** One count without a model, which a second reader hasn't repeated, found enough common rhyming words in the pronouncing dictionary for [23 of the 24 orders](../NOT_RUN.md#g4-a-dictionary-program-for-rhyming-verse).

A cheaper check on states that we already have [isn't run](../NOT_RUN.md#g4-reversible-changes-against-loras-on-the-messages-already-read). It couldn't change the next step, and it would spoil the first study's panel.

## After the first stage: we stop spending on G4

**No candidate is left that is worth a run, so nothing further is bought for G4. We recommended that the owner freeze it as a negative result.** Two of us checked the record on 2026-12-27, each alone and without a model.

**The owner froze the experiment the same evening, in their own words.** They were typed in another session at 22:23 ET and read there by the host. The minus and the at-least sign are written in plain characters here.

> "T1 has just reached a real decision point. The LoRA written into weights versus kept beside them finished: -3.3% and +4.6% speed advantage, against the predefined >=5% on both. Exact undo passed, and both answered all 24 correctly. The measurements don't establish either form is faster.
>
> I'd freeze this G4 experiment as a negative result, keeping the reversible mechanism and the option to reopen it for a use case where an adapter genuinely beats simpler alternatives. No more spending on this benchmark."

Our reading, no wider than the words:

- **What is frozen is this experiment,** the written-in form against the same file beside the weights. The words don't close G4 as a goal.
- **The reversible mechanism is kept.**
- **The owner kept the option to reopen it for a use case where an adapter genuinely beats simpler alternatives.** The words leave that choice with the owner. The two suggestions at the end of this section are ours.
- **No more is spent on this benchmark.**

What we had found before the owner's words:

- **What a freeze would cover:** what we tried. It doesn't show that no such skill exists.
- **What stands:** a change written into the stored weights of a running model and taken out again with every byte restored.
- **A change of stored weights can in principle be computed beside them.** For a fixed linear layer in exact arithmetic, (W + D)x = Wx + Dx. That doesn't make the copy beside the weights simpler or as cheap: D may need a full matrix, and a separate product at each changed layer needs access inside the runner. The two can also differ numerically. They did in [the first stage](state/beside/RESULT.md), which didn't isolate why, and which found no lead in speed of the size that its rule asked for.
- **A change that the LoRA of its bytes couldn't express was already compared.** [A 4,092-byte edit](../inkling_warp_v12/generation/README.md) moved three matrices by rank 2,048 each. The two-bit LoRA of the same bytes has rank one and couldn't express that displacement. On eight development requests it gave the same token sequences, and four examples in the prompt solved all eight.
- **What is missing is a skill** where even an ordinary adapter beats the best prompt or program on held-out tasks. The owner's regime of 2026-12-27 was never trained, because [no candidate passed the gate before it](#what-a-next-candidate-needs-before-any-model-runs).
- **What we suggest should reopen it:** a clear benefit on held-out tasks over the strongest cheap alternative that applies, or a concrete need in deployment, such as a runner that can't take an adapter beside its weights. Both are our suggestions, and neither is in hand.
