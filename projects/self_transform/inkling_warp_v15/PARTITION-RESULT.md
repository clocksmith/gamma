# Inkling generated all 96 replies without fetching another expert after the first token

**The real GPU transferred 61–70% fewer expert bytes per panel than the previous six-expert implementation. Ordinary cached examples shared the saving.** The scheduled specialist took 127.82 seconds for sixteen requests and cached examples took 129.77. The 1.50% difference falls short of five percent. Retire a speed selector on this panel. Self-Transform stays at **Rung 2**.

[Device totals](PARTITION-TABLE.md) · [Paired timing](PARTITION-PAIRS.md) · [Cost of choosing](HORIZON-TABLE.md) · [Separate control](PARTITION-CHECK.md) · [Frozen design](PARTITION.md)

## What is on each side

One research model on Jupiter used 7,835,222,016 bytes of packed experts on the GPU and the same amount in host memory. It retained the other model weights, a 125,411,328-byte temporary upload area and routing metadata. Total tracked GPU buffers peaked at 13,512,629,600 bytes. The largest sampled process RSS was 8,735,031,296 bytes. Those accounting scopes differ. Driver allocations, file caching and short-lived copies still matter.

The [ordinary calibration](TRANSFER-RESULT.md) selected 64 experts per layer from the same training pairs. Its 424 bytes expand to 12,288 bytes of addresses. No rearrangement occurs at a specialist switch. All eight of the original 128-way choices are available while reading each prompt. At the first answer token **as input**, the router chooses eight of the 64 resident experts. All 48 network visits still run. The restriction changes what the model can compute. It requires its own identity for caching and deployment.

The scheduled edit, fresh edit and examples still uploaded 84.75, 85.01 and 112.56 GB respectively to process sixteen warm prompt suffixes. No subsequent expert transfer or host route readback was required. The preceding [six-wide trial](NARROW-RESULT.md) used 280.00, 285.27 and 286.88 GB. The byte comparison counts actual expert submissions on both implementations. Changes in placement, prompt traffic and the serving policy all contribute. Timing across those separate sessions cannot isolate a speedup. No live customer session was measured or modified.

## What reproduced

* All six initial controls passed. For each program one unrestricted request reproduced the complete prior logit trace. The restricted path matched a separate ordinary selection-bias control on every score. That control also had zero expert uploads in the tail, though it read indices back to the host.
* In the full trial, all 48 first executions solved every one of 324 checks for their function. All 48 repeats matched the corresponding complete token and logit digests. The [CPU grades](TRANSFER-TABLE.md) for the selected profile were byte-identical including the prediction digests. Relative to the **unrestricted** GPU model the scheduled program changed one text, the fresh one three and four examples none.
* Both runs verified the packed bank against the source through bounded readback before and after serving. The 64 single-answer factual traces in each run and three saved prefixes matched their references. The factual check ends before the restriction applies. The [longer probe](TRIPLES.md) is separate. This was an external binding with state cleanup. No in-place checkpoint edits or weight backups were needed for undo.

## Where a chooser runs out of room

The forward comparison suggested 2.02% against cached examples. Using both orders reduced that to 1.504%, with a descriptive paired 95% interval of −0.572% to +3.378%. The interval against the other specialist also spans zero. These supplementary intervals apply the earlier [warm estimator](gpu/warm_report.py) to the sixteen development cases. The two repeats of a case stay together.

Even picking the fastest method with hindsight for every request saved only 1.420% over the best fixed method. Under the [additional setup calculation](HORIZON.md), no positive number of repeats gives a larger advantage on these times. Including the actual cost of predicting the choice would make the bound less favorable. This comparison addresses only the three available methods on familiar requests. It does not test a new skill, a dynamically discovered program or a production switching policy.

## Evidence

The [control run](receipts/partcheck/guard) and [full run](receipts/part01/guard) passed the external service checks. The full trial observed zero engine time for both monitored peers during the timed requests. Its 68.405-second service pause was between requests. Setup through load took 51.92 seconds including the first audit. Both audits together took 13.78 seconds. The separate control run, prior fitting, 73.98-second calibration, transfer to the grader, decoding and evaluation are outside the warm service totals.

Verify PARTITION-RESULT.sha256 and run bash verify.sh. The records include [control events](receipts/partcheck/events.jsonl), [comparison events](receipts/part01/events.jsonl), [scheduled](receipts/part01_timed.score.json), [fresh](receipts/part01_fresh.score.json) and [cached](receipts/part01_shots.score.json) results. No reserve accessed.
