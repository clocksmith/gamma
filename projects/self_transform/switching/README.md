# Can one loaded model switch adapters cleanly? A check before running Inkling

**Doppler's calls for switching, used by a careful caller, pass all four checks on a made-up tiny model. The caller clears the conversation before it puts an adapter in, and lets nothing else run meanwhile. Reploid misses one check: when a new adapter fails to load, the old one is gone too. On Inkling itself there is no result yet: the graphics driver ended our one try before the first switch.**

[REAL-RUN.sha256](REAL-RUN.sha256) locks the files of that try, and was published before it started. [What happened](#the-try-on-inkling-on-31-december) is below. [The second try](#the-second-try-gave-no-result-either) on the same day gave no result either. [REAL-RUN-2.sha256](REAL-RUN-2.sha256) locks its files, and was published before it started. [A third try](#the-third-try-fixed-before-it-starts) is planned, and [REAL-RUN-3.sha256](REAL-RUN-3.sha256) locks its files before it starts.

An **adapter** is a small file (here a LoRA) that changes a model which is already in memory. A **switch** puts one in, or takes it out, without loading the model again. While a model talks, it also keeps a **memory of the words so far** (its KV cache). If that memory survives a switch, the next answer mixes two models.

## What we checked

| Check | Tested before? | Doppler's calls and our caller, tiny model | Reploid's code, no model |
| --- | --- | --- | --- |
| 40 switches, each under a second, with the right scores after each | no | passes | not run |
| With the adapter out, 32 different prompts score exactly as on the plain model, to the last bit | no | passes | not run |
| The memory from one adapter is refused under another | in part | passes | not run |
| Two sessions stay apart, and a new adapter that fails leaves the old one in place | in part | passes for an adapter that doesn't fit | one request at a time; **loses the old adapter** |

- **Doppler has two guards against old memory.** It refuses to put a prepared adapter in while the conversation still holds words, so a caller resets first. And it clears its working memory at the start of each ordinary answer, before it can bring back a saved conversation that fits. `loadLoRA` and `unloadLoRA` themselves clear nothing. A separate call, `advanced.generateWithPrefixKV`, starts from a saved memory that the caller hands in. We didn't test that one.
- ***Corrected on 31 December:*** this page said that a caller must also reset after taking an adapter out, because without it three old words were used again. That happened only in our tiny model, which lacks the second guard. A second reader found this in Doppler's code. We still reset both times, which does no harm.
- **Reset and switch are two calls,** so a caller also has to keep other work out between them.
- **Doppler checks a new adapter before it changes anything.** One that doesn't fit is refused, and the old one keeps its exact scores. We didn't test a failure in the middle of the exchange itself.
- **Reploid takes the old adapter out before it gets the new one.** We ran its real code with a stand-in for the model, and let the new adapter fail to load. The plain model was left, and Reploid reported no adapter. In a second trial, the layer that serves requests closed the session, so the model has to be loaded again. In the first, on the layer below, the session stayed open and the next request for the old adapter loaded it again. No answer came from a mix or from the wrong adapter. We didn't test a failed download.
- **What is ours, not Doppler's:** the tiny model, its memory with the clearing of it (without Doppler's second guard), the store for saved conversations, and the caller. Doppler's own store needs a graphics chip. Our copy follows its code: a saved conversation from another adapter is thrown away and computed again, and one from the same adapter is used again. We let the tiny adapter change the memory on purpose, so that a mix would show.
- **The Reploid result needs its setting that keeps an adapter between requests.** Without it, Reploid takes every adapter out after each request.

## Does the test notice mistakes?

We built in five mistakes, one at a time. Each fails the checks that it should.

| Built-in mistake | Checks that fail |
| --- | --- |
| The adapter stays in after its removal | 1, 2 and 3 |
| One score is off by its last bit after an adapter goes out | 1, 2 and 3 |
| An old memory is accepted under a new adapter | 3 |
| The old adapter goes out before the new one is ready | 4 |
| Something of the old adapter stays only when one adapter directly replaces the other | 1 and 3 |

An earlier version compared six decimals and missed the change of one bit. The same reader found that. ***Corrected on 31 December:*** until then, check 1 took its reference for the second adapter right after the first one. When we put the last mistake of the table in both sessions, the old reference inherited it, and only check 3 noticed. Now each reference comes from a session of its own, and the 40 switches go through all six kinds: in, out and across, for both adapters. The result is the same. The logs are in [outputs.txt](outputs.txt). To run it with your own copies of [Doppler](https://github.com/clocksmith/doppler/commit/46f913f65) and [Reploid](https://github.com/clocksmith/reploid/commit/976492bbb), at the versions we used:

```sh
DOPPLER_DIR=/path/to/doppler REPLOID_DIR=/path/to/reploid node --test switch_preflight.test.mjs
```

Doppler's own five tests of this area passed too. None of them clears a real memory, and they make one or two switches without timing them.

## The try on Inkling on 31 December

**It gave no result about switching.** The graphics driver ended it at the 17th of 152 calls. The adapter files had been checked, but none had been put in yet.

- **Our leading explanation is how short prompts are sent to the chip.** With Reploid's setting for Inkling, Doppler cuts a prompt of more than 64 tokens into pieces and sends the work in many small steps. By its code, a plain prompt of 64 tokens or fewer goes out as one large batch, with all 48 steps of the model together. The first 16 prompts had 105 or 106 tokens, and all of them finished. The 17th had 29. It was the first to go that way, and the driver gave up waiting for the chip. Its time limit for such work is set to 2 s on that machine. That is a setting. We didn't measure how long the batch ran.
- **That fits, but one crash doesn't prove it.** We read the batch from the code, not from a recording of the chip. A large batch can also keep more memory in use at once, and we can't say which step hung. We won't repeat the crash on purpose.
- **The report was poor.** Its error line said only "AbortError". The new version names a lost chip, says how far it got and saves its report after every call.

### The second try gave no result either

**Our own test stopped it after two minutes, before the first request. We saw no sign of another driver hang.** While a model loads, Doppler opens a second graphics device to check the memory, and closes it again. Our test almost certainly took that for a lost chip. The model finished loading, and the kernel log shows no timeout and no reset. This says nothing about switching, for or against it.

- **We could show the false alarm without a chip.** Our test together with [Doppler's memory check](https://github.com/clocksmith/doppler/blob/46f913f65/src/memory/unified-detect.js) and a made-up chip raises it every time, while the session's own device stays usable. A second reader found the same on their own. The report of the real run doesn't say which device was closed, only that one was closed on purpose, 53 s after the start.
- **Why nobody saw it before.** Two reviews asked whether the test misses mistakes. Nobody asked whether it stops a healthy run. The tiny model never goes through that check.
- **We didn't start again as things stood.** The third try below has a corrected test, another review, and new hashes.

### The rules of the second try, fixed before it started

It sends every prompt in small steps, with and without an adapter alike, and checks that setting before the first call. It tests switching in one session. It leaves open whether short prompts are safe with Reploid's own setting.

- **It passes** only if all 152 calls finish, all comparisons with a reference match bit for bit, no part of an earlier prompt is reused across a switch, the adapter that doesn't fit is refused, and each of the 40 switches alone takes less than a second.
- **If a switch alone takes a second or more, the test stops there.** We report the missed limit and leave the remaining checks open. Other work runs on that machine, so such a miss doesn't show that switching is too slow.
- **It can't settle why the first try crashed.** Calls 17, 49 and 123 use the prompt of 29 tokens that hung. For each one we report the time and the number of steps sent to the chip. Less than a second would weaken the idea that the computing alone needed 2 s. But one large batch keeps more memory in use and can take longer than its small steps, so the cause stays open either way.
- **If the chip is lost again, we stop.** There is no third try without a new plan.

### The third try, fixed before it starts

**The rules, the 152 calls and the order of the switches stay as in the second try.** Three things in the test are new:

- **Only the session's own graphics device counts.** If Doppler closes another one, that is a note in the report. If the session's own device is closed or lost before the end, the test still stops.
- **An empty answer gets its own name.** If Inkling's first token is a special one, Doppler rejects the answer. The test stops there and reports an output error, not a lost chip.
- **We also looked for guards that could stop a healthy run.** A second reader sent all 152 calls through Doppler's real code with made-up weights, and found no other. The real model and the real chip can still behave differently.

**Two rules for reading the report,** because the test can still miss the right name for a loss:

- If Doppler says "Pipeline device is lost", we count that as a lost chip, whatever status the report gives.
- We expect only the notes about Doppler's memory check. Any other closed device is looked into before we call the run a pass.

**It is the last try for now.** If it gives no result either, whatever the reason, we stop and publish why. Another one would need a new yes from the owner.

## What we expected a run on Inkling to take

**Before the try, our sum was 5 to 9 minutes on one graphics chip if only the next word is scored, or 16 to 23 minutes with answers of 20 tokens.** The try doesn't settle that. The model took 69.5 s to open, after about 54 s that include checking its files. The 16 finished calls and the stall together took 107.7 s, which is too little to say how long all 152 would take. The sum came from times measured in other work:

- **Loading:** 49 to 61 s ([49 s](../inkling_warp_v16/resident/RESULT.md), [57 s](https://github.com/clocksmith/reploid/blob/976492bbb/docs/evidence/grounded-writer/README.md), [61 s](https://github.com/clocksmith/reploid/blob/976492bbb/docs/evidence/paid-adapter-exchange/README.md)). One of these also counts a first check. Another job's peak graphics memory was [21.24 GB](../inkling_warp_v16/chat/RESULT.md).
- **40 switches:** a 70 MB adapter took [87 and 390 ms to put in](https://github.com/clocksmith/reploid/blob/976492bbb/docs/evidence/grounded-writer/README.md) and 1 to 2 ms to take out. That makes 3 to 16 s for 40 of each, before the reset. Those were plain loads, not adapters prepared ahead. **Nobody has timed the reset on Inkling,** so the limit of one second is still open.
- **199 calls of the model,** as many as the test on the tiny model makes. The next word took [1.2](../inkling_warp_v16/resident/RESULT.md) to [2.4 s](https://github.com/clocksmith/reploid/blob/976492bbb/docs/evidence/inkling-adapter-studies/tensor-byte-range/README.md), and an answer of 20 tokens [4.5 to 6.6 s](https://github.com/clocksmith/reploid/blob/976492bbb/docs/evidence/grounded-writer/README.md).
- **Not in the sum:** the reset, preparing the adapters, and a second session.

## What the tiny model can't show

How a graphics chip clears its memory, how much memory 40 switches leave behind, and Inkling's real scores. It also says nothing about whether an adapter is any good.

## Where this is in the code

- Doppler: `src/client/runtime/lora.js` lines 158, 188 and 328, and `resetGenerationState` in `src/client/model-host/model-session.js` line 440. The faked reset is in `tests/integration/lora-session-ownership.test.js` line 37, and the store for saved conversations in `sequence-state.js` line 362. Both guards: `src/client/runtime/lora.js` line 188, and `src/inference/pipelines/text/generator/generator.js` lines 111 and 255.
- Reploid: `setAdapters` in `shared/infrastructure/scoped-model-provider.js` line 166, and the closing of the session in `packages/reploid/src/adapters/resident-execution.js` line 121.
