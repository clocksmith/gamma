# Written rules saved memory and lost nine requests

**Learning a short guide from the owner's examples got 119 of 160 requests right. Keeping all examples got 128.** The guides needed 786 MB of working history instead of 2.98 GB. They took 763 seconds to write. Keep the examples when possible.

[Plan](PLAN.md) · [Comparisons](COMPARE.md) · [Original writer](WRITER.md) · [Two-job trial](note-practice.zip) · [All requests](note-full.zip) · [Recovery with actual turns](../chat/PLAN.md)

## What Inkling learned

In each of 20 jobs the model had 16 earlier requests with two confirmed decisions. It wrote its own two short instructions from that feedback. The 40 conditions included 37 stopped by the length limit. No human repaired them. The model saw only the header and the written conditions after the common conversation at serving time. The first decision was correct 137 times and the second 138 times. Both had to match.

| Rival | Both right | Guide fixed | Guide broke | Jobs up / tied / down |
| --- | ---: | ---: | ---: | ---: |
| Plain Inkling | 101 | 31 | 13 | 13 / 3 / 4 |
| Application code | 110 | 30 | 21 | 9 / 6 / 5 |
| Four retrieved examples | 120 | 18 | 19 | 7 / 5 / 8 |
| All examples | 128 | 15 | 24 | 4 / 8 / 8 |
| All examples plus two small output corrections | 132 | 13 | 26 | 4 / 8 / 8 |

The one-request difference against retrieval hides 37 requests where only one approach succeeded. No selector was trained on these disagreements. The [larger model](../giant/RESULT.md) got 116 with examples. The [exploratory combination of rules and examples](../consult/FALLBACK.md) got 141 after its threshold was chosen on these outcomes. These familiar development requests cannot determine a winner on new tasks.

## Where the cost went

The [original collection](../CACHE.md) took 1,075.44 seconds for 320 requests and updates. Writing and serving began with those labels available. Both used the same checkpoint in separate private worker runs on Jupiter. The guide files alone occupy 12,048 bytes. The input examples, identities, role, question definitions, scheduler and runtime are additional. The guides can retain sensitive details.

| Method using existing feedback | Both /160 | Serving input for all jobs | History buffers | First per job, median | Later uses, median | 160 requests |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [All examples outside chat](ISOLATED.md) | 125 | 14,529 tokens | 3,203,174,884 B | 25.13 s | 2.108 s | 797.93 s |
| [First example per answer pair](SHORT.md) | 117 | 3,752 tokens | 1,107,258,936 B | 8.401 s | 2.150 s | 480.93 s |
| Learned guide | 119 | 2,119 tokens | 785,999,028 B | 5.881 s | 2.017 s | 405.90 s |

The guide saved 75.03 seconds on 160 requests versus first examples. Writing it consumed 763.38 seconds just for the jobs. The resulting 1,169.28 seconds exceeds both other request totals. Counting the full teacher process (914.42 s) and serving process (600.39 s) gives 1,514.81 seconds in addition to original collection. Even if the full serving difference of 78.55 seconds repeated with a new cold start every time, it would take 12 such runs to repay that writing process. Those repeats are a projection. A persistent session can avoid many cold starts.

The serving worker took 46.56 seconds to start, 92.20 for the initial chat and 2.05 for the role. First uses included 76.12 seconds of activation. The following 140 requests took 288.76 seconds, with 2.365 seconds at p95. The 20 exact repeats took 41.62 seconds and final recovery took 2.90. Tracked device peak was 13.51 GB and sampled process RSS peaked at 9.53 GB. These can overlap. The provider counter advanced during one teacher job and none of the original serving requests.

Every repeat, the original conversation, both factual probes with full score hashes and the resident expert digest passed. This is an advisory branch on an unchanged conversation. It leaves open learning while a conversation grows. The [regime audit](REGIME.md) rules out tuning the selection of the first examples here. Do not change the guide length or the writer after reading these outcomes.

## Verification

Rebuild both inputs as described in the [writer record](WRITER.md). Use the parent directory, fresh destinations and the reconstructed development key.

```sh
shasum -a 256 -c -s notes/RESULT.sha256
python3 -B records.py open notes/note-practice.zip test-a
python3 -B records.py open notes/note-full.zip test-b
python3 -B notes/check_serve.py test-a guide01/inputs.json notes/note01.sha256 check-a.json
python3 -B notes/check_serve.py test-b guide02/inputs.json notes/note02.sha256 check-b.json --truth "$TRUTH" --queues receipts/queues
cmp check-a.json test-a/audit.json
cmp check-b.json test-b/audit.json
```
