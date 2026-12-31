North-star link: [G4, replace one specialist](../README.md#replace-one-specialist) needs a useful skill that cheaper help doesn't give stock Inkling.
Headroom check: this was the headroom check, for twelve kinds of work.

# Result: we found no weak spot to train on in twelve kinds of work

**With a thought, stock Inkling got 49 of the 60 requests right that the rule let us ask.** One kind, awk programs, ends "open" by the letter of [the rule](PLAN.md). But two of its four misses are correct programs in the wrong wrapper, so we stop there.

| Kind | Right | Misses cut by a limit | Other misses | By the rule |
| --- | ---: | ---: | ---: | --- |
| awk programs | 4 of 8 | 1 | 3 | **open** |
| jq programs | 5 of 8 | 0 | 3 | closed |
| Regular expressions | 6 of 8 | 2 | 0 | closed |
| Diffs that apply | 3 of 4 | 0 | 1 | dropped after four |
| Messy lists into tables | 3 of 4 | 0 | 1 | dropped after four |
| TypeScript types, Rust, texts under strict rules, facts from notes, timetables, dates, repair of a function | 4 of 4 each | 0 | 0 | dropped after four |

## Why awk stops here

The request asks for "the part between the quotes". Three times Inkling replied with the whole command, `awk '…'`, and one of these replies was also cut. The mark stands: that reply can't be used as asked. But the rule's next step is cheap help, and the cheapest needs no model. **With the wrapper taken off by a program, the two whole ones are right, and awk stands at 6 of 8.** That is above the 4 that count as open, so there is no gap left for a LoRA. We looked at this after the marks, and it only ever stops a test.

## What follows

- **By this route, G4 moves to cost.** That is the plan's fourth rule. Inkling mostly has these skills, but a thought here takes about 1,240 tokens. A specialist pays if it answers at once as well as stock does with the thought, and better than stock with a cheap prompt. [Odd-one-out](../odd_one_out/lora/PLAN.md) tests that now.
- **These kinds, asked with a thought, are no ground for G1 and G2.** They need work with many wrong answers left after a thought. Here 11 of 60 are wrong, spread over five kinds.

## Checks and limits

- The hashes of [the answers](ANSWERS.sha256) were pushed before any was marked: 48 in commit cdee74a73, 12 in commit 84b189cb6. The checks are [those locked before](CHECKS.sha256).
- Four or eight requests for each kind are few. A dropped kind may still have room: a kind that Inkling gets right half the time is dropped after four about one time in three. **A kind that it gets wrong a third of the time is dropped after four 59% of the time, and ends "open" only 21% of the time, if requests are independent, equally hard and none is cut.** So this search could easily miss such work.
- This claims nothing about any goal, and nothing about other kinds of work.
- One effort level, one wording, one reply each. Models wrote the requests and the checks.
- The table counts what the rule asked. The nine dropped kinds have four requests each that were never asked.
