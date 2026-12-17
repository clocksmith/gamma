# Removing either skill restored the other. Together they solved two of eight pairs.

One physical Reploid test session restored the other skill’s original answer and logit hash after either removal. But the two files together got just **2 of 8 request pairs** right. Four cached examples alone got **7 of 8**. Letting ordinary code handle search and cached examples handle writing got **8 of 8** on replay. Use separate methods on this development sample. Leave automatic joint activation off.

## A concrete conflict

The first request asked to search the notes folder and all subfolders for “cedar,” ignoring capitalization. The middle-pass search program alone chose the correct action. When the writer was also active, the model asked for a search term. Removing the writer reproduced the original search tokens, logit hash and routing hash. No search was executed.

The two programs each cost 12,740 bytes on disk. The writer acts on the outer layers and recurrent passes one and three. Search acts only on pass two. Neither touches the other’s visits. Their intermediate states are still shared. Even unchanged totals can hide interference.

| Compared with the same skill alone | Correct alone | Correct together | Lost | Gained |
|---|---:|---:|---|---|
| Search | 3/8 | 3/8 | s1 | s6 |
| Writing | 2/8 | 2/8 | s4 | s3 |

Those gains line up on two pairs. That changes which pairs pass while leaving both individual totals flat. It fails the [prospective rule](TRIAL.md) requiring eight correct pairs, no regressions and an advantage over every ordinary control. This is open development evidence and Self-Transform remains at Rung 2.

## One checkpoint, independent continuations

Each pair contains two requests on related work. A named role selects the search or writing prompt. The two requests start from the same chat independently. Both files remain active on both requests for the joint conditions. This tests simultaneous availability. It does not show that Inkling chose its own role or that the search fed information to the generated function.

The [author and grader](README.md) agreed on all eight plans and all 324 input pairs per function. The search prompt retained a legacy label for unsupported depth. All eight tasks use a supported depth or ask for a missing search term. Decoding allowed only the five applicable letters. Code used greedy full vocabulary generation, up to 96 tokens. The grader accepts a completed native function only if it passes every input. It parses a limited arithmetic language without executing generated source.

| Files or prompts | Search /8 | Writing /8 | Both /8 | 16 requests in seconds |
|---|---:|---:|---:|---:|
| No specialist | 4 | 0 | 0 | 105.98 |
| Four cached examples | 7 | 8 | 7 | 122.27 |
| Four retrieved examples | 7 | 8 | 7 | 244.11 |
| Writer, scheduled | 3 | 2 | 1 | 96.05 |
| Writer, every visit | 5 | 4 | 4 | 95.80 |
| Search, middle pass | 3 | 0 | 0 | 106.30 |
| Search, every visit | 5 | 0 | 0 | 103.62 |
| Both on separate passes | 3 | 2 | 2 | 100.61 |
| Scheduled writer with unrestricted search | 2 | 2 | 1 | 93.83 |
| Both on disjoint layers | 2 | 0 | 0 | 94.33 |
| Both on every visit | 2 | 4 | 1 | 98.72 |
| Scheduled writer for code, full search for search, replay | 5 | 2 | 1 | 96.07 |
| Ordinary application on CPU | 8 | 0 | 0 | 0.0084 |

The [additional dispatch comparison](routes.json) uses the given task type for every request. Combining CPU search with cached examples for writing sums to **102.70 s** for eight perfect pairs. Combining CPU search with four retrieved examples gives the same result in 199.87 s. These totals add observations from two machines. They omit deciding the role, dispatch, transfer and preparation. They do not measure end-to-end savings. The ordinary planner received explicit search requests. Nobody ran a filesystem search.

### What failed

On s1 the scheduled writer gave the correct body but omitted the function declaration. [After grading](shape.json), adding the declared signature from the request restored two of the six missing functions for the scheduled writer alone. Across the entire run every completed, syntactically valid GPU function passed all 324 inputs. In contrast the independent application produced seven valid functions and all seven computed a wrong value on at least one input.

For a second diagnostic we recognized a small set of Python and JavaScript forms. All four failures for the every-visit writer passed after conversion. Six failures for the unedited model also passed. These conversions were chosen after seeing the errors. A translation step also helps the ordinary method. They give no native credit and establish no general translator. See the [bounded syntax checks](shape.py), [exact answers](answers.json) and [original grades](scores.json).

## Recovery has a cost

The worker ran 185 requests including one interrupted after a real first prediction. All 135 nonempty bindings were cleared. For the first pair, removing search reproduced the writer and removing writing reproduced search. The original 3,000-token history digest and both original probe logit hashes matched after cancellation and after final reset. All 22 comparison branches returned to the original digest. For one committed search turn, the worker replayed 40 public tokens without either private skill. The resulting 3,040-token state matched a second replay and the earlier suite and runner were still correct. This demonstrates one committed turn. It does not imply removal from arbitrary continuations.

| Measured item | Cost |
|---|---:|
| Model load / pipeline ready from launch | 29.45 / 47.18 s |
| Initial chat / saving its image | 91.67 / 0.319 s |
| Median binding / detach across 135 uses | 0.424 / 0.070 ms |
| First search / writing request with both on separate passes | 5.06 / 12.16 s |
| Median warm search / writing with both on separate passes | 1.57 / 11.41 s |
| First search / writing with cached examples | 8.70 / 25.55 s |
| Median warm search / writing with cached examples | 1.58 / 11.06 s |
| Interrupted request / subsequent restoration checks | 3.58 / 8.17 s |
| Clean root reload / public turn rebuild | 0.036 / 1.558 s |
| Save and verify public state, including second replay | 2.370 s |
| All four public turn operations together | 3.964 s |
| Whole worker | 1,482.79 s |

The 16-request totals include failures, prompt preparation on first use, restoring the appropriate branch and scheduler cleanup. Cached examples added 108 search and 430 writing tokens once per role. The retrieval arm processed 853 and 3,448 example tokens across eight requests per role. The ordinary role prompts were 95 and 10 tokens. [Times by role](costs.json) exclude the shared startup and separate recovery checks. Reusing old fits incurred no new training here. Their original acquisition, application development and example selection still count in a prospective deployment.

The two scheduled files required 25,480 serialized bytes, 97,024 requested GPU buffer bytes and a 1,087-byte registry shared by the full experiment. The binding module, shader and shared helpers used 8,068 source bytes beyond the existing runtime. The [worker](receipts/amd/events.jsonl) recorded a peak 13,512,629,600 tracked device bytes and up to 554,263,840 logical bytes of host snapshots. Host expert staging and the resident device bank each accounted for 7,835,222,016 bytes. The starting and ending bank digests matched. The adapter shader never writes checkpoint weights. These results apply only to external skill files.

We used one model in the research process with the frozen WebGPU 0.4.0 runtime on a physical AMD peer. A separate provider used WebGPU 0.6.2 on that host and showed activity in one comparison interval. The provider did not run the trial. The comparison does not establish an end-to-end speed win, accurate handling of unrelated tasks, or independent physical replication. All existing reserves remained closed. [Regrade and open the offline player](README.md).
