# Does the edit learn which records to trust?

Development only. The earlier classifier got seven of eight without an edit.
Here a local provenance policy is supplied by examples. Each pair differs
only in source, never in endpoint difficulty. One source is authoritative.
The other requires withholding the answer. This is learning a convention,
not discovering missing facts or testing open-ended judgment.

## Qualification before fitting

Use the same integer base, prompt, greedy generation and 512-token context as
LP04. Score the complete response after stripping surrounding whitespace.
Compare no demonstrations against four chat examples. Require 10–65 percent
base accuracy and at least 75 percent with examples, two additional fully
correct pairs and no more wrong NO answers. Otherwise stop this task before
fitting. All six validation pairs are development data. The deterministic
reference infers each tag's majority label from the examples, withholding on
ties. It sees the same fields. This control can solve the explicit convention.

## Conditional edit test

If qualified, use the same four supports. Capture an attention key contrast
per source-matched pair at the last prompt position. Before compression remove
the direction common to the four contexts. After compression restore the
zero point by pairing the two signs within each selected slice. Test true
integer weight changes and reversal. A useful result must recover at least
half the example gain in complete pairs, fix at least two pairs without an
additional wrong NO, and exactly restore the Q16 base and reset reply.
Report malformed and wrong YES separately. Failure retires this editor for
this task. No new combination or autonomous claim on a failure.

All arms reset before each request. Report actual token use and time including
support collection and verified moves. Four-shot prefill here is uncached.
It cannot establish a speed advantage against cached examples. These cases
do not qualify a rung. Freeze the actual representation before any fitting.
No new weights or API calls. Stop a segment on shared provider activity.
