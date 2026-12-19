North-star link: G4 step 1 needs one specialty where a prepared transformation can still add quality. This run looks for that room in WGSL repair.
Headroom check: The [helper screen](../helper_screen/RESULT.md) has none left for quality. With thinking allowed, plain Inkling got 474 to 477 of its 480 rule items.

# Does WGSL repair leave room above thinking Inkling?

A development measurement. The session that will build the transformation wrote these 24 [tasks](tasks.mjs), so no result here is blind or supports a specialization claim. Qualification needs fresh tasks from a separate author.

Each task gives a one or two sentence spec and a broken function. Inkling returns the whole corrected function. The [grader](grade.mjs) compiles it with Dawn on Mars and runs it on held-out inputs against a separate JavaScript reference. A task counts only if every input is right. Every reference solution passes and every broken version fails.

| Arm | Thinking level | Passes | Prompt |
| --- | --- | --- | --- |
| `t0.9-p3` | 0.9 | 3 | task only |
| `t0.9-p3-notes` | 0.9 | 3 | [general WGSL notes](notes.txt), then the task |
| `t0.2-p3` | 0.2 | 3 | task only |

Greedy decoding on six Jupiter CPU threads. Prompt, thought and answer share the checkpoint's 1,024 positions. The answer keeps 260 tokens and the thought gets the rest, so the notes arm has less room to think. The result reports every thought or answer that was cut.

**Rule.** WGSL repair goes forward if the best arm solves at most 18 of 24 and at least four of its failures come from finished thoughts and finished answers. If most failures are cut-offs, the window is the limit and the tasks must shrink first. If the best arm solves more than 18, write harder tasks or take the next shortlist item.

The notes were written after the tasks by the same session. They state language rules and name no task. Weight-only, execution-only and combined arms follow only if this gate passes. A compiler error message fed back to Inkling is a further rival this run leaves out.

Files are pinned in [FREEZE.sha256](FREEZE.sha256).
