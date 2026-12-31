# Arms with looked-up passages: closed at the headroom check

North-star link: [G4](../README.md#g4-specialization) needs a skill that a weight change adds and that stock Inkling with cheap help doesn't have. These arms would have made the cheap help stronger.
Headroom check: stock Inkling as reader, with a program behind it, already got [29 of 32](SCREEN.md#after-the-marker). On those requests an adapter leads clearly only with all 32 right, and it would save about 4 seconds a request.

**The made-up catalog is closed. The arms with looked-up passages don't run, and nothing is trained.** The host decided this on 2026-12-27, after the marks, and the reviewer agrees.

**The frozen stop at 30 did not hold.** The screen got 29, so its rule said to go on with this page. Closing is a separate, later decision about spending. It shows nothing for or against an adapter, and doesn't show that one is impossible.

## The arms that don't run

Inkling would have answered 32 fresh requests from looked-up passages of the catalog, once directly and once after a thought.

**They could only raise the bar for an adapter.** Training would need three things shown: that an adapter can be accurate enough, that it serves requests more cheaply, and that there are enough requests to repay it. No result of these arms shows any of them.

**The program already solves the catalog once it has the facts.** What is left is reading the wording of a message.

## What an adapter could still win

**Accuracy: only a nearly perfect adapter would show a lead.** This is an illustration of a longer test. It supposes that the reader is right 29 times in 32, that all answers are independent, and that a clear lead is at least 8 more right with a one-sided sign test at .05. The screen doesn't establish that rate, and G4 doesn't ask for that 8.

| The adapter's true rate | It leads clearly in 128 requests | In 256 |
| ---: | ---: | ---: |
| 95% | 28.8% | 55.3% |
| 97% | 55.3% | 89.9% |
| 99% | 82.2% | 99.8% |

**Time: about 4 seconds a request.** Every row uses the screen's prompt, with its 793 common tokens read once and kept. A message then adds 69.78 tokens on average.

| Way | Reads | Writes | Seconds a request |
| --- | ---: | ---: | ---: |
| The reader, as it ran | 3.2 s | 4.3 s | 7.5 |
| The reader with a shorter answer of about 12 tokens, never tried | 3.2 s | 1.4 s | 4.6 |
| An adapter that writes only the kit, about 4 tokens | 3.2 s | 0.5 s | 3.6 |

- **The rates are the screen's:** 1,251 seconds for 27,609 tokens read, and 139 seconds for 1,180 steps written, 12 side by side.
- **Keeping the common part isn't measured here.** The table supposes that all requests can share it.

**Training: a scenario, not a plan.** The draw has 11,010 solved cases.

| Supposed | Result |
| --- | ---: |
| One pass at 3.2 seconds a row | 9.79 hours |
| Requests that repay it, at 4 seconds saved | 8,808 |
| The same, at 1 second saved | 35,232 |

- **The 3.2 seconds were measured on [the odd-one-out LoRA](../odd_one_out/lora/evidence/training.jsonl):** 1,645 seconds for 508 rows of at most 62 tokens, on attention only. About a third of the catalog's cases are longer, by a count on a public draw. Training the MLP too would cost more.
- **One pass may not be enough** to recall about 3,000 kit numbers. Nobody has measured that.

## What stays

**When the knowledge fits a table, a short reader with a program behind it is the rival to beat.** Here nobody had tuned it.

**What reopens the catalog:** a reason to expect enough requests to repay the training, and a sign that an adapter can recall this many facts nearly without a miss.
