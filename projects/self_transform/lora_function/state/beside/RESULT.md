# Writing the cut in did not lead by 5%, so we stop spending on it

**By the rule [fixed before the run](PLAN.md#the-rule), `r2b4` written into the weights is retired, on this runner and at this session length.** Its lead over the same file kept beside the weights was -3.3% on one set of 12 questions and +4.6% on the other. The rule asked for at least 5% on both.

A tie goes to the simpler form by our reading of the owner's rule. The owner hasn't ruled on ties.

[Hashes of the receipt and answers](OUTPUTS.sha256), pushed before the replies were marked. [Reader](read.py).

| Block | Form | Set | Steps | Seconds, switching included | Switching in and out, s | Writing, ms a step | Right of 12 |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | written in | X | 3,081 | 427.93 | 3.14 | 93.6 | 12 |
| 2 | beside | X | 3,046 | 423.29 | 0.008 | 94.5 | 12 |
| 3 | beside, block 1's tokens forced | X | 3,081 | 414.35 | 0.009 | 90.1 | 12 |
| 4 | beside | Y | 2,865 | 391.96 | 0.008 | 89.8 | 12 |
| 5 | written in | Y | 2,865 | 373.81 | 3.22 | 81.3 | 12 |

The leads compare equal tokens: block 1 with block 3, and block 5 with block 4. On set X 5 of 12 replies were equal token for token, so the replay ran. On set Y all 12 were equal.

## This run can't say which form is faster

- **The two sets disagree in sign.** In both, the form that ran later was the faster one.
- **The run has no measure of its own wobble.** It never repeats one form on the same tokens. The nearest thing is blocks 2 and 3: the same form and questions, and nearly as many steps. Writing took 4.7% less time a step in the later one. That is as large as the leads.
- **The machine's load** read 5.8, 6.2, 6.4, 6.3 and 7.0 at the ends of the five blocks. The fastest block ended at the highest reading. Readings at the ends can't exclude load as a cause.
- **So it shows one thing only:** neither form led by 5% on both sets.

## Why the side products, timed alone, predict less than 5%

- **Writing in saves little, by that timing.** The side products take 0.40% of a step of writing. That is about 1 second a set.
- **It costs more than that here.** Going in and out took 3.1 to 3.2 seconds a set. The plan's 6.6 seconds came from an earlier run that counted its byte checks too.
- **At these rates the switch pays for itself after about 13 minutes of writing,** and the saving then approaches 0.40% of the writing time. No longer session was measured, and this is no ceiling.
- **At 32 directions a matrix the side products take 0.49% of a step, also timed alone.** The plan's condition for a run with another small cut was 5%, so none follows. Timed alone, the products may find their numbers in fast memory more often than in a real step. That would make both shares too low.

## Quality and cost

- **Right answers:** 12 of 12 in all five blocks. The two forms gave equal answers on all 24 questions.
- **File:** the same 484,264 bytes for both.
- **Tensors in use:** 966,528 bytes written in, 3,858,432 beside. The plan counts this as no difference.
- **Resident memory:** switching added none that we could measure, for either form. Each set added about 5.5 GB with both.
- **Undo:** every byte of the 120 matrices was restored after each use. Stock's repeated answer was equal, and so were its numbers for the prompt.

## A correction to the plan

**The plan said that the two forms "make the same change up to rounding". That was wrong.** On the warm-up prompt they lay up to 9.43 apart, where each lay up to 34.09 from stock.

- **The forms aren't the same change.** The written-in form skips 205,241 weights that lie off its grid. The beside form adds its products at every weight.
- **A possible cause of the 9.43** is those skipped weights, made larger when a small difference changes which experts the model picks. This run doesn't identify the cause, and we haven't tested it on the real weights.

## What each form asks of the runner

- **Beside:** the engine's block had to change. [beside.py](beside.py) replaces four pieces of its source, which hold the five products, and builds a plain and a cached version. Both are swapped in while the file is in use.
- **Written in:** the runner's code stays as it is. The change is made to the stored weights by [compact.py](../../compact.py).

We draw no verdict from this.

## Not measured

Longer sessions, other runners, a graphics chip, and a change that isn't low-rank. The questions were open ones, 24 in all, from one skill where [stock is as right as the file](../even/RESULT.md).
