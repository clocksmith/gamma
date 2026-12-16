# Mark a value in the sentence before naming it

**Can Inkling identify more arguments by editing the original sentence in place?** [Four examples](OUTLINES-RESULT.md) missed 35 requests first at the field name. [Scoring later values early](POTENTIAL-RESULT.md) led to 38 correct validation paths. [Combining two histories](MIX-RESULT.md) could at best reach 39. Change the sequence of decisions while keeping every original answer, domain and demonstration available.

## An exact change in representation

For a request like “send mail to sam” the output form might be `email_sendemail| send mail to [sam](person)`. This is inert text. The decoder must reproduce every original word including those outside the arguments. It decides to open an argument before a word, to close it after a word, then to name the completed argument. At most four nonoverlapping links are allowed. The final word must start a link if none has been marked. A link must contain at least one word. The 38 legal labels and 32 actions are unchanged. Retain the 48-token limit and score an overrun as failure. No recovery of a missing word by a fuzzy match.

Stripping the marks recovers the entire request. Reading out the links recovers ordered arguments and exact spelling. Repeated phrases can have several valid annotations on new requests. All 192 training plus 64 validation cases have a unique monotone alignment. An independent regular expression recovered the same requests and calls on all 256. The longest annotated training response is 48 tokens including termination. The longest validation response is 45. The validation total is 1,488, up from 894. The extra work must be charged.

This changes output structure and the instruction together. It does not alter checkpoint words. The [separate name versus phrase comparison](PAIR.md) leaves unmarked words out, holds a predicted action fixed and uses eight examples of that action.

## Fixed contrasts

Compare the unmodified catalog, the four original retrieved examples reformatted as annotations, the [shared rank-one program](CALLS-RESULT.md) with the catalog and the same program with those examples. Use the exact same 192-example library as [the combined packet](BOUND.md). Its 15,934 bytes plus framing, policy, two signed thresholds, the complete new instruction and a digest cost 16,173 bytes. This test uses the same file for every method. Untouched alternatives can omit the edit and a prompt without examples can omit the demonstrations. The expanded arrays and program interpreter remain separate.

Measure all four paths greedily given every correct preceding token, using the actual final capped vocabulary scores. Keep all token choices except the two binary boundary decisions unchanged. The program may add one shared offset to the opening marker and one to the closing marker. Each offset ranges from −3,072 through 3,072 in units of 1/256 of a logit. Break score ties by smaller token ID. This is a label-free operation at serving time. Only the assessment uses reference labels.

Every correct opening or closing decision is a half interval of possible integer offsets. Intersect them per request. An incorrect action or role makes its rectangle empty. Find the two offsets maximizing the number of satisfied rectangles. Some optimum closest to zero is on the product of the endpoints and zero because the intersection of any set of rectangles is itself a rectangle. Break ties by lower sum of absolute offsets, then lower absolute opening offset, then smaller signed opening and closing offsets. Direct checks covered 14,850 marker decisions and 100 small rectangle problems compared to exhaustive search.

## Decision

Exclude each domain in turn when fitting both offsets. Score only that domain and sum all six. Also give the full fit and the unmodified count. The original reference path scores in source order are 16, 35, 24 and 37 out of 64. Advance only if **both** the full and omitted-domain counts reach 40/64 and at least five over the same source with the original output format. Prefer higher omitted-domain score, then full score, then the first listed source. If none advances stop this representation. All four use the existing model. No fresh development calls or new training here.

A qualifying source must still generate actual answers on all 128 open requests with an unmodified rival using the same annotation rules. Include the strongest existing application controls. Keep every original factual answer and recover the entire model and logit hashes. Require a gain of 13 complete calls at matched cost before a fresh evaluation. Account for all postprocessing and the longer output. No inference of improved accuracy from a theoretical threshold bound alone.

## Recount

Run `python3 -Bu inline_trace.py desks.json retrieved.bnd` on the pinned six-thread worker and capture the events on standard output. Maximum 90 minutes, 52 GiB RSS and four MiB of recorded scores. Run `python3 -B inline_report.py inline01` twice on the original grading host. Preserve only validation case digests, decisions and marker scores. All reserved cases remain sealed. No real tool calls.
