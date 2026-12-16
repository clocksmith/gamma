# Agreement among the two strongest grammar runs and the representative prompt

| Retrieval and edit | Both correct | Retrieval only | Edit only | Neither |
|---|---:|---:|---:|---:|
| Same answer | 51 | 0 | 0 | 17 |
| Different answers | 0 | 17 | 12 | 31 |

Three-way agreement 44/56 correct among accepted calls.

Majority vote with retrieval first on ties, over 128 requests

* Correct actions 117
* Right field lists 74
* Whole-call vote 71
* Action vote with retrieval fields 66
* Field vote with retrieval action 71
* Separate votes 70

The whole-call vote fixed 7 and broke 4 relative to retrieval.

Recorded work for the three policies combined, 84,637 input tokens, 5,348 outputs, 1960.39 s for prefill and generation.

Separate votes fixed 7 retrieval errors and broke 5 successes.

With answers known, choosing either whole response could reach 80. Mixing action and field sources could reach 80. Allowing a third whole response could reach 82.
