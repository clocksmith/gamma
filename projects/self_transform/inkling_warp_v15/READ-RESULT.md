# Six blocks already supply 61 complete assistant calls

**A readout from block 6 got 61 of 128 complete calls right. The same training procedure at block 48 got 60.** The early method solved twelve the full one missed and missed eleven it solved. General requests dropped from 18/24 to 14/24. This fails the [predeclared rule](READ.md) for using six blocks everywhere.

[All depths and paired results](READ-TABLE.md) · [Recorded grades](receipts/read_grade.json) · [Capture](receipts/read01.jsonl)

## What appears early

Before Inkling runs its recurrent core, the linked decoder extracted **72** correct ordered field lists against 66 at full depth. It identified 98 correct actions against 102. Among the 20 inbox requests it solved 14 instead of 11. The full-depth readout gained one in media and four in general. The early readout solved more in scheduling, inbox and travel. Intermediate linked results were 54, 51 and 57 after 18, 30 and 42 blocks. Additional depth did not steadily improve this task.

Even selecting the best earlier depth and linkage independently per desk with access to the answers gets **no** domain to 80%. Stop the five-desk discovery route using these fixed readouts. Whether an ordinary domain-level choice fixed from fitting examples would recover the performance of the full computation is a different question.

## Accounting

This is a measurement **during a full run**. Skipping 42 of 48 block calls would avoid 87.5% of those calls. No shortening, wall-time saving, GPU performance, autonomous choice or in-place edit was measured here. Each FP32 program uses 2,413,290 bytes. Each depth required 30,265,344 bytes of temporary state recording for all 384 requests including training. The readout requires the correct broad domain and prefill. No predicted tool ran.

The Jupiter CPU pass took 301.21 seconds over 5,727 prompt tree nodes with 20,785,000 KiB peak process RSS. All 24 final feature batches and the full 30,265,344-byte output matched the earlier run, as did the model and probe digests after removing the observer. The four earlier recordings added 121,061,376 bytes on disk. One full model did all the work.

On Mars, two runs of the eight earlier fits took 23.36 and 23.42 seconds, peaking at 718,913,536 bytes. Independent grading processes took 1.20 and 1.43 seconds, peaking at 509,509,632 bytes. All program files and per-case results were byte-identical. Recount with python3 -B read_report.py read01 and verify READ-RESULT.sha256. Only open development data were used.
