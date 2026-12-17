# A fair ordinary shortcut

**These requests contain every fact needed for the decision. A good application can answer outside the long chat and preserve it unopened.** Give that option the same resident and examples. The [main test](PLAN.md) remains open development. Outcomes include the cost of making the right choice, regardless of whether the learner writes a note, uses its examples or adopts a simpler alternative.

The [common serving worker](consult.mjs) uses one physical Inkling in one scheduler session. Keep the model and its identity, chat, approvals, exact answer grammar, task order and factual controls fixed. Run each variant as a distinct process, always starting from the 3,000-token conversation. Close one process completely before admitting the next. The long chat remains restorable even for isolated tasks.

| Method | When first called | Repeated work |
| --- | --- | --- |
| All examples in an isolated task | Leave the chat intact and process the role, job header and 16 corrected examples outside it. | Restore the corresponding isolated history. |
| Short list of examples | Append the job header and the first example of each observed answer pair, in arrival order, to the common chat and role. | Restore the job from the shared history. |
| Inkling's own notes | Append the same header and model-written conditions to the common chat and role. Use the measured writer's files without editing. | Restore the job from the shared history. |

The isolated arm adds 14,529 tokens to 20 separate contexts. The short list adds 3,752 tokens in all, including headers. Both lengths were computed from the 320 feedback items alone. For each learned condition charge the full cost of producing the file. Compare lengths including the original and compressed decision guide, the role header, verification and caches. The model must see the exact same 160 new requests. Do not credit independence from context to a method which only works because these particular requests are self-contained.

For each method, run a practice check on one past example in each of two jobs. Require one original and one exact repeat per job. Proceed on working builds to 160 originals and 20 repeats. The first round pays the creation cost at each switch, including verification overhead and job snapshot creation. The seven remaining original rounds measure warm use. Score all 160. Keep repeats for checking. Require the restored device-local chat hash, identical full probe answers and unchanged resident expert digest. An incomplete or invalid trace cannot support a claim.

Replaying the already known feedback in a new process does not repeat the 320 original user interactions. Report their prior collection cost where applicable. Include this limitation in cost comparisons. The stored example counts, new input and original worker signatures are fixed here. The learned note input digests must be fixed after the writer passes its checks and before evaluating any note predictions.

Run `serve.py isolated` or `serve.py examples` followed by the paths to the original cache worker, the [shared worker](../branch/PLAN.md), pinned tokenizer and two empty destinations for a practice build and a full build. For `serve.py notes` also pass `--writer` followed by the verified teacher output directory and its original input JSON. Use `--public` for a compact receipt. Compare generated `transfer.sha256` files against the appropriate pins. Pass the result directories to `node test-serve.mjs` for a mock scheduler check. Production model downloads and service changes are outside this test.
