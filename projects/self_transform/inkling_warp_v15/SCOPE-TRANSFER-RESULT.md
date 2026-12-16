# Ordinary code handled 33 of 36 new search requests across both versions, but read too far once

A single request to search a single folder with recursion off caused the revised parser to request nested files. **Do not deploy this parser.** Given the intended arguments, the compatibility rule handled every version change and reversal. The limited remaining headroom ends the proposed ten-point accuracy comparison on this panel.

| Requests | Intended fields supplied | First parser | Revised parser | Out-of-scope reads with revised parser¹ |
|---|---:|---:|---:|---:|
| First 18, used for revision | 18 | 16 | 18 | 0 |
| Next 36, revision already frozen | 36 | 32 | 33 | 1 |

¹ Count requests on which any of the three attempts accessed an extra file. All three answers must pass, including the old tool after reverting. Two processes reproduced the same non-timing records. The [recount](SCOPE-TRANSFER-TABLE.md) separates changed, unchanged and missing-term requests. The typed control uses the intended interpretation and measures compatibility alone.

## Errors

The original parser missed the meaning of skipping subfolders and folding case. The [revision](interpret.mjs) used those examples. On [fresh requests](search.inputs), the unchanged parser failed 3, 7, 11 and 17. The revision corrected only 3. It still treated a case-sensitive adverb as permission to ignore case (7), missed “recursion off” (11), and mishandled the negation in “without folding case” (17). No references were changed. Request 26 mentions a prior project code. This fixture contains no previous code, so clarification is necessary.

## Scope of the result

Both sets came from the same independent writing session, using three folders, six tags and balanced categories. The new wording leaves shared structure. A third of each set lacks a term. On the 24 new requests with a term, the revised policy solved 21. This measures generated English against two pinned Reploid Grep implementations in a simulated filesystem. It does not measure a model, a real conversation, a GPU or a production session. Median times in the table exclude conversation handling, module loading and grading. The residual issue is correctly identifying field values before invoking the tool. The [first protocol](SCOPE.md) and [second protocol](SCOPE-TRANSFER.md) specify the checks.

To repeat, run node scope_panel.mjs PATH_TO_REPLOID INPUT from this directory with each of scope.inputs and search.inputs twice in new processes. Compare the hashes and outcomes, excluding ms. Run python3 -B scope_report.py to check the four recorded runs.
