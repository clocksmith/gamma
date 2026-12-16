# The query and output edit completed 65 of 128 assistant calls

**The action was right on 117 requests. Wrong fields cost 52 of those successes.** On the [open assistant requests](DESKS.md), the 15,959-byte program preserved all 15 original factual answers but missed the [80-call development screen](POINTER.md). The comparison with the equally scheduled query, key and value program is separate.

## Where the errors overlap

[Matched requests](STAGES-DELTA.md) show 10 gains and 19 losses against [retrieval with phrase checks](LOOKUP-RESULT.md). The [76-call policy](BY-DOMAIN-RESULT.md) and this edit both succeeded on 54 requests. Only the new edit solved 11. Only the older policy solved 22. Both failed 41. Even choosing the better complete answer separately for every request with advance knowledge of the key would give 87. A ten-point gain over 76 requires 89. This closes routing between these two sets of completed answers as a path to that target. It leaves corrections inside a call untested.

The [original comparison](STAGES-TABLE.md) records 18 gains and 20 losses against the earlier 67-call combination. The 128-step fit beat step 64 on unweighted validation loss, 0.41113 versus 0.46615. It made 368 of 422 correct choices on reference histories. Value choices went from 138 to 135 of 143. Teacher-forced choices can look strong even when a generated reply leaves out a field.

## What ran

One six-thread CPU fit used 192 training requests and a second pass with 142 substituted examples. The edit started at the incoming user marker. It used separate five-bit query and output factors for local and global attention. The expanded coefficients used 87,552 bytes. The process peak was 31,118,088 KiB over 3,242.76 seconds. The final selected packet was available after 2,663.95 seconds. This is one fit on a shared host. The clocks do not establish a service speedup.

All seven post-fit and post-removal model and probe checks returned to the original digests. The six post-removal checks alone took 131.02 seconds. Each evaluation discards its edited suffix. This experiment makes no claim about restoration of a continuing chat. The same 15 factual probes were repeated in six settings.

[Program](receipts/stages01_stages.bin) · [Training and recovery](receipts/stages01.jsonl) · [Scored calls](receipts/stages01.score.json)

The host graded the complete responses twice using [the pinned procedure](pointer_grade.py). Recount without model weights or any reserve.

~~~sh
shasum -a 256 -c --quiet STAGES-RESULT.sha256
python3 -B pointer_report.py stages01 | cmp - STAGES-TABLE.md
python3 -B pointer_delta.py stages01 | cmp - STAGES-DELTA.md
~~~
