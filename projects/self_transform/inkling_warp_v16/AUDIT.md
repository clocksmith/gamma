# Regime audit after the short draft studies

**The experiments verified that one assistant can change how it reviews a reply. None tested whether giving feedback makes the next job easier across a large catalog.** That is the [question we now need to answer](../INTENT.md).

| On the same 64 familiar drafts | All four correct | What failed |
|---|---:|---|
| [Files reading six internal states](../inkling_warp_v15/preview/RESULT.md) | 45 | Nine gains and sixteen losses against the 52 correct cached reviews |
| [Isolated questions](../inkling_warp_v15/branches/RESULT.md) | 17 | Shared computation saved time at the cost of a weak starting answer |
| [Verify while reading](../inkling_warp_v15/verified/RESULT.md) | 52 | Preserved all judgments, saved 2.72% over the faster alternative with setup and recovery |

The last two approaches held the questions or the answers fixed. They had no route to improved answers from user feedback. All three measured one role. One role snapshot required 305,037,312 bytes, plus the original 269,910,016-byte thread. An implementation can share common history, evict, compress, use a smaller prompt or serve a different task in code. Multiplying a single observed snapshot by the number of skills is not a measurement of its best attainable memory cost.

The cached reviewer got 244 of 256 individual decisions correct. At most 12 drafts could improve. The [already frozen correction trial](../inkling_warp_v15/signals/PLAN.md) needs seven more correct drafts than the strongest control. Seven gains with no losses means repairing at least 58% of those errors, and a stronger control leaves less room. Finish that one record on its original terms. Stop optimizing that panel. The same packet size that limited a six-state reader says little about a stream with many related jobs. A 16 KiB restriction could be wasting available memory. The results do not identify it as the cause.

## Change the question

Follow twenty jobs as their owner gives feedback. Ask what happens on the next unfamiliar item before revealing its correction. Come back to the job after other jobs, activate either of its two checks independently and remove one. Preserve the original conversation exactly. Charge for every item used to learn, the state needed for the next correction and the final representation. Show the actual size, accuracy and time at different resource budgets. Let the simplest method that serves the workload win.

Two different measurements matter for a larger local general model. With no private examples it measures the practical benefit of personalization. Given the same examples it is also a technical rival. Include ordinary code, retrieval, a strong cache, calibration and adapters. Treat any missing comparison as a gap. No past score, including the original 5% or seven-draft gates, carries over. A gain on these open tasks still needs a fresh blinded test plus independent replay.

Nothing here licenses reading existing reserves, changing a live service or shipping a feature.
