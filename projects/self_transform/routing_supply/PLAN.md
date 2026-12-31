# Rules for the count

Goal: [G3](../README.md#execution-order), lessons that Inkling keeps from feedback. A test needs real recurring work with hundreds of separate cases that someone already answered. These rules decide which public source may carry one, before Inkling is asked anything.

They weren't pushed beforehand, so only our private notes show when each was set:

- **Before the archive was opened:** the eight questions, the 20 shuffles, the parts' shares, and how a case and a unit are chosen.
- **After it, before either reader saw a report:** the exact form of the reading test, and the draw of its requests by a hash of the development file.
- **After the cheap programs had been scored on development:** the test of cards. It learns and scores on the history alone.
- What changed on the way stands at the end.

## What a source must show

| # | Question | Pass |
| --- | --- | --- |
| 1 | One real, recurring job? | Real requests to one office, each with its own published answer. Neither may be known to come from a model. |
| 2 | May we use it? | Its terms allow it, and the site lets automated readers in. |
| 3 | Enough separate cases? | Two closed panels of at least 260 groups each. If only one reaches its size, one panel, for values seen before, and we say so. |
| 4 | Can the answer be found from the request? | Two fresh readers, each alone, name three values for each of 40 requests. At most 2 may be missed by both. |
| 5 | Too easy for a cheap program? | The best one gets at most two thirds. |
| 6 | Anything to learn? | On at least 200 requests the best cheap program beats the commonest value by 10 points, and beats 20 repeats with shuffled values. |
| 7 | Does it fit? | At most 1,500 tokens for every request, with at least two of the four nearest solved cases. |
| 8 | Do mistakes repeat? | Reported, not judged: how many development misses repeat a mistake that the history had already shown. |

## The count

One unit is one tracker, one project and one field. Allowed are "Component" and fields that a tracker made for a team, category, area, component, subsystem, module, product or domain. An issue is a case if all of this holds:

1. One known account created and reported it.
2. The title and description as filed can be restored from a complete change log.
3. The field was empty at filing, or held a collecting value such as "general".
4. Another account changed it first, with no recorded comment, file or change of the text before that.
5. That change left exactly one value, which stayed the only one for 30 days. For components, the whole set is rebuilt backward from the issue's present components, and every change must fit. For other fields the changes must join up, but the present value isn't compared. The change log must be complete, and the 30 days must end before 2022. The trackers with cases were stored from 4 January 2022 on.
6. Title and description have 20 to 1,000 characters together, and no e-mail address.

**Two gaps in the program** touch none of MongoDB's 1,520 cases, as a check of the raw records shows: a removed component whose name is missing, and changes by two accounts within one second. They could only let in too many cases elsewhere.

## Which unit goes on

Only cases settled before 2018-01-01 decide: their first change plus 30 days lies before that day. Of issues that link to each other, the earliest counts. The program follows links through later cases too. With links among the early cases alone, the same single unit passes, with the same 1,100 cases. A unit needs at least 1,000 such cases, 10 to 80 values, and no value above a third. The largest goes on.

**Its parts:** linked issues form one group, and so do texts whose words overlap by .8, or by .5 from one reporter. The oldest 50% of the groups are history, the next 15% development, the newest 35% closed. A case counts in a part only if it was settled before that part's end.

## The test of cards

[top5.py](top5.py), written before it met a real case. No model takes part.

- **Learning.** The nearest average is replayed through the history, with only the cases already settled at each request. A component's card holds up to 12 words of requests that it wrongly lost, and up to 12 of requests that it wrongly won.
- **Use.** Among the first five components, a card's words can lift one over the first. How many words that takes is chosen on the practice part.
- **Controls of the same length:** cards without any mistake, cards learned from shuffled answers, and cards of random words.
- **Stop.** The practice part is the newest quarter of the history. The learned cards must lead the nearest average by at least 1% there, never by fewer than 2 requests, and must beat the cards without mistakes. Otherwise this test doesn't open the development requests. The cheap programs had been scored on them before.

## Changed after the archive was opened

- **Rule 5, after everything had been counted once.** The first count only looked at the recorded change. A reviewer showed, before anything was published, that the report could have had another component all along. On MongoDB 517 of 2,037 cases fell away: in 267 the first change replaced a component, in 249 another one stayed beside it, and 1 had no full 30 days. That count had passed the rule on 200 requests. The corrected one doesn't. No case came in, and nothing that anyone had read moved into the closed part.
- **Rule 4.** The archive has no list of attached files, so the very first count found no case. Files added after filing come from the change log. Files sent with the report can't be seen.
- **Values are the tracker's numbers, not names.** An early count took names, and 7 renamed components stood twice. It was withdrawn before the reading test.
- **Row 7** once asked for four examples in 80% of the prompts. It was changed after seeing lengths on another source, before any answer.
- **Row 8's program** first weighted words differently from the scored one. Now both agree on every request.
