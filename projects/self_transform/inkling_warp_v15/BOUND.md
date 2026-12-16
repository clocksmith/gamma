# Can one small program use both retrieval and an attention edit?

**A 15,934-byte packet recovers all 192 fitting examples for nearest-example prompting and the exact trained [attention edit](CALLS-RESULT.md).** The next question is whether they repair different failures when running together. Exact reconstruction on a development machine alone is no evidence of a better assistant.

## The file

| Part | Bytes |
|---|---:|
| Format, initialization seed, two lengths | 12 |
| Six catalogs, demonstrations, example tie order, task and effort instructions, zlib | 5,552 |
| Changes to 12,032 int8 coefficients from the original seeded initialization, zlib | 10,018 |
| 72 unmodified FP32 scales | 288 |
| Original program checksum and combined checksum | 64 |
| **Total** | **15,934** |

Use the CPU generator and initialization order in [programs.py](programs.py), seed 151935. Reconstruct each byte modulo 256. Generating the initial directions afresh is possible only for a compatible runtime. Verify the recovered program digest before use. Include the issue and its cost when considering other runtimes. No inference-time random draw changes the recovered network. The uncompressed original is 12,360 bytes. This is a storage technique available equally to an ordinary adapter.

The support stream stores every action and annotated user utterance from the six examples per operation. A one-desk position reconstructs the original tie ordering without embedding identifiers. The reader reconstructs the 38 field names and checks the six domain definitions. Use the public [request formatting, four-neighbor rule](desks.py) and [grammar](DECISIONS.md). Rebuild all 64 validation and 128 development prompt sequences exactly. Only the newly supplied text, broad domain, and generic rule and tokenizer are external at request time. The validation and development exports are references for checks, never a source of additional demonstrations.

Before freezing this comparison, unpacking on Mars recovered all 72 sites and every retrieved prompt. Flipping a byte in the header, support or checksum caused rejection. The packed SHA-256 is e329e51ade8370829172802e4b2ae70dc7a3795eaf34f44b665a25737a2acfd0. Do not publish the source text or packet. The support source and attribution are in [DESKS](DESKS.md). Packing does not reduce the live program to 15,934 bytes. Record the expanded coefficients, host peak, prompt processing, cache and measured setup work.

## Same edit in two places

Reuse the frozen [grammar comparison](DECISIONS.md) for its three relevant unmodified conditions. Catalog has neither component, near has examples only and shared has the edit only. Two new conditions use the same edit and the same retrieved examples. Earlier applies the edit from the start. Turn applies it beginning with the final user marker and retains it during generation. Use identical arithmetic, suppressing earlier corrections in turn after computing them on the same rows. This compares placement without simulating a timing win from cached prompt reuse. Apply the full program to unrelated probes in both arms.

The primary test is whether **turn** fixes at least 13 more calls than it breaks against every single component and the stronger ordinary fixed pair, with at least 80 complete calls and every known fact preserved. Keep earlier as the matched full-sequence control and report its paired result. An ordinary external caller can execute both. A tie cannot identify a unique benefit of editing resident weights. The user's 90 percent target still needs 116 calls. Count successes absent from both components. Report the change in the edit's effect in the presence of retrieval. For turn this also changes placement. End after this test on a miss. The tier is open development only.

Run python3 -B bound_book.py TOKENIZER DESKS receipts/calls01_shared.bin NEW_PACKET on Mars. On Jupiter run python3 -Bu bound_run.py desks.json NEW_PACKET FRESH using the pinned six-thread launcher and one resident checkpoint. Cap this comparison at 160 minutes, eight MiB output, 52 GiB peak RSS. Check removal after each policy and checkpoint after each domain. On Mars grade twice with python3 -B bound_judge.py FRESH DESKS JUDGE TOKENIZER. Recount with python3 -B bound_report.py RUN. No calls leave the simulator. All reserves remain closed.
