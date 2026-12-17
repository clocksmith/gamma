# Preserve the individual question's numerical path

**The first packed run failed exact agreement on its first draft.** All four binary answers matched, but 32 of 36 isolated full output rows differed from asking the question alone. The four identical rows came from the four one-question subsets. The normal write-enabled reference matched its corresponding solo read. History, both earlier fact results and the expert bank passed restoration. The [first run](receipts/amd/events.jsonl) ended there under the [original stop rule](PLAN.md). No accuracy or serving result follows from it.

The same question produced the same full hash across every tested two-, three- and four-question group, including reverse order. Even the first 16 tokens of the ordinary 64-token continuous request, which cannot attend to later tokens, differed from their solo result. Doppler's pinned src/config/schema/execution/kernel-thresholds.schema.js selects a tiled half-weight multiplication starting at 32 rows. The first question is 16 tokens long. Adding a second crosses that boundary.

## One prospective correction

For isolated questions only, [select the kernel](width.py) using the question's 16 rows and leave the physical dispatch at the real size of the batch. Count how often this prevents a different selection. Do not change the normal prompt, serial path, continuous comparator, cache arithmetic, task, scorer or thresholds. Require every isolated full logit hash to match without rounding. Rebuild using the original worker as input. The new derived source manifest has SHA-256 `771d95a2d98c52b4294eb68b593a01d9ce2629543a0c92ec1c542c51fd1e8e8a`.

Run sequence 1 first as permitted after a fault. Require both development drafts to pass every original check and log a changed kernel selection for every isolated group of two or more. If either condition fails, stop this attempted repair. Otherwise run sequence 0 once as a new development attempt. Preserve the original and technical runs separately. Use the unchanged decision criteria in PLAN.md. Charge the chosen operations and keep the original continuous comparator's native optimized paths.

~~~sh
python3 -B width.py build "$STUDY/worker/doppler" "$FIX/worker/doppler"
cp "$STUDY/inputs.json" "$STUDY/guard.mjs" "$FIX/"
shasum -a 256 "$FIX/worker/doppler/closure.sha256"
python3 -B width.py verify "$RETURNED_RUN" 771d95a2d98c52b4294eb68b593a01d9ce2629543a0c92ec1c542c51fd1e8e8a
~~~

A successful repair could establish numerical isolation for these comparisons. It cannot recover a timing or quality claim for the failed worker.
