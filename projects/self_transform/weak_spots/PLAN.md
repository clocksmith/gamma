North-star link: [G4, replace one specialist](../README.md#replace-one-specialist) needs a useful skill that cheaper help doesn't give stock Inkling. This looks for one in twelve kinds of work at once, instead of in one kind at a time.
Headroom check: this is the headroom check, for all twelve. With cheap help the last seven candidates left between 0 and 8 misses in 32.

# Where does Inkling stay weak, even after a thought?

## The audit: seven candidates, and cheaper help each time

Goal 4 starts from a LoRA that clearly beats stock Inkling *with* a thought and solved examples. Each time so far, that help or one more try closed most of the gap.

| Skill | Stock at its weakest | With cheaper help | What a LoRA got |
| --- | ---: | ---: | ---: |
| [Evidence reconciliation](../lora_function/ceam/RESULT.md) | 16 of 40 | 40, with a thought | 30 at once |
| [Exact characters](../lora_function/char/RESULT.md) | 43 of 240 | 199, with a thought | 61 at once |
| [State tracking](../lora_function/state/examples/RESULT.md) | right already, at length | three examples gave 89% of the saving | the saving |
| [Reploid's tool calls](../lora_function/calls/RESULT.md) | 1 of 48 | 46, with a list, examples and a short thought | none trained |
| [Database queries](../lora_function/quick/sql/RESULT2.md) | 92 of 128, with a thought | 104 of 128, with looked-up examples | 109 |
| [Shader repair](../wgsl/prompts/RESULT.md) | 45 of 64 | 52 with examples, 59 with a thought | none trained |
| [Whole shaders](../wgsl/second_try/RESULT.md) | 21 of 32 | 24 to 27, with one more try | none trained |

**What was wrong was the order.** We picked a skill, built its test, and only then learned that stock Inkling has it or nearly has it. Each time that took half a day or more. No byte limit or pass mark explains the misses.

**What changes:** first a cheap look at many kinds of work, all with a thought. Then we go deep only where Inkling stays weak. The same answers help [goal 2](../NOT_RUN.md), which needs other ground than database queries: work where Inkling is often wrong and a check exists.

## The look

Twelve kinds of work, eight requests each. Two separate agents write them under [one contract](CONTRACT.md), with a program that checks each reply. They know neither the model nor its mistakes.

| Author | Kinds |
| --- | --- |
| [Tools](tools.mjs) | jq programs, awk programs, regular expressions, TypeScript types, Rust, diffs that apply |
| [Words](words.mjs) | texts under strict rules, facts from corrected notes, messy lists into tables, timetables, dates and deadlines, repair of a JavaScript function |

Stock Inkling gets [the request alone](weak.py): no notes, no solved example. It thinks at effort 0.2, for at most 3,000 tokens, and may answer with 1,200. Its window is 5,120 tokens, and the longest request takes 766, so none shortens a thought. It decodes greedily on Jupiter's processor, 12 requests side by side. Every reply that is code runs in [a sandbox](box.mjs).

## The rule

1. **The first four of each kind.** A kind with 3 or 4 right is dropped.
2. **The other four of the kinds that are left.** A kind is **open** if at most 4 of its 8 are right and at least 3 of its misses weren't cut by a limit.
3. **At most two open kinds go on,** those with the fewest right. In a tie, the one with fewer cut misses goes first, and then the one that stands first in the table above. Each gets a plan of its own with new requests, and there stock gets all the cheap help: solved examples, a thought, and one more try with the check's message where a user would have one. A LoRA is planned only for a kind that stays weak with all that.
4. **If no kind is open,** goal 4 doesn't look for missing skills in stock Inkling any more by this route. Then the claim has to be cost: the same answers for less.

What luck does, by calculation, if nothing is cut and all requests of a kind are equally hard:

| Inkling's true share of right replies | Survives the first four | Ends open |
| ---: | ---: | ---: |
| 20% | 97% | 97% |
| 35% | 87% | 83% |
| 50% | 69% | 55% |
| 65% | 44% | 24% |
| 80% | 18% | 4% |
| 90% | 5% | 0% |

So it finds what is really weak and lets some middling kinds go. With twelve kinds that Inkling masters at 80%, one would end open by luck about four times in ten.

**It claims nothing about any goal.** It only chooses the next test.

## The order

1. The requests and checks are done, a reviewer from another model family has read them, and their hashes are pushed: [what runs](MADE.sha256) and [what marks](CHECKS.sha256).
2. The two [examples](examples.mjs), which are outside the 96, are asked first, to see that asking and marking work.
3. The first 48 are asked, their hashes pushed, and then they are marked. The same for the rest.

## Limits

- Four or eight requests for each kind are few. A kind that is dropped may still have room.
- The authors, the builder and the reviewer are models. What they find useful or hard may not be what a person does.
- One wording, one effort level, one greedy reply.
- The reviewer's corrections came before any request was asked. It found ways to cheat the checks, such as a diff that rewrites the hidden test, and these are closed.
- A diff with a wrong line count in its header doesn't apply and counts as wrong, even if the change is right. If diffs end open, the cheap help is another form for edits, and that comes before any training.
- The requests and good replies are published here. They can't serve a blind test later and may not be used for training.
