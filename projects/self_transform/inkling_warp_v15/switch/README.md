# Change a skill without starting the conversation over

An isolated one-owner Reploid session uses two small data files and a pinned Doppler worker. The test is prospective and [open](TRIAL.doc.jsonl). The [search fit](../GREP-RESULT.doc.jsonl) and [writer fit](../../inkling_warp_v14/DIRECT.doc.jsonl) are reused without training. The role text, search choices and 3,000 token conversation remain ordinary inputs. No generated function or search plan runs against a filesystem.

## Inspect the recorded run

[The measured verdict](RESULT.doc.jsonl) separates behavior from recovery. [KIT.md](KIT.doc.jsonl) describes the offline player. Give the player a new destination and the same Inkling tokenizer used for the study.

~~~sh
shasum -a 256 -c -s FREEZE.sha256
shasum -a 256 -c -s EVIDENCE.sha256
python3 -B verify.py verify "$TOKENIZER"
python3 -B ledger.py
python3 -B compare_routes.py "$TOKENIZER"
python3 -B shape.py
python3 -B exhibit.py "$TOKENIZER" "$NEW_DIRECTORY"
~~~

The first two Python checks verify the complete run and times. The next two describe secondary replays after the initial comparison. Neither changes the original grades. Open `skills.html` locally or extract `skill-files.zip` and use `python3 -B recount.py` in its root for a standard-library check starting from decoded answers. This check requires no access to reserves or production services.

## Rebuild for a physical AMD peer

Start here, with the tooling and runtime from [Step 1](../step1/README.md). Use a new staging folder. The scorer sees both answer sets. The peer receives only the worker, service guard and unlabelled inputs.

~~~sh
shasum -a 256 -c FREEZE.sha256
bash ../step1/rebuild.sh "$DOPPLER" "$SCRATCH"
python3 -B ../step1/repair.py "$SCRATCH/worker/doppler"
python3 -B input.py "$TOKENIZER" "$SCRATCH/inputs.json"
cmp "$SCRATCH/inputs.json" receipts/inputs.json
python3 -B build.py "$SCRATCH/worker/doppler" "$REPLOID"
cp ../step1/guard.mjs "$SCRATCH/"
(cd "$SCRATCH/worker/doppler" && shasum -a 256 -c -s closure.sha256)
~~~

Check the 3,424-file worker digest against CLOSURE in [verify.py](verify.py). Use the same provisioned dependencies, lease and service checks as the other open trials. The command from the worker parent on the AMD test host is `flock -n .device node guard.mjs desk01 0 "$PROVIDER_PID"`. Keep the original provider live and separate. The guard launches its own low-priority process. This custom session does not change the provider's adapter limit or bypass a production cache check.

## Program format

[pack.py](pack.py) builds the bytes from published fits. Each file starts with S16P, then three 32-byte SHA-256 digests for the model manifest, shader and original fit. The next 12,032 signed bytes supply the three shared pairs of factors. Three little-endian FP32 gains for each of the 48 block visits take 576 bytes. A final 32-byte SHA-256 covers the preceding bytes. Total 12,740 bytes. The registry pins the digest of each entire file and the allowed bindings. A checksum alone cannot grant trust.

[bind.mjs](bind.mjs) checks the entire set before uploading anything. Each bound skill expands to a 48,128-byte FP32 vector plus 16 bytes per enabled visit in the requested buffers. Device allocation granularity and driver overhead can exceed those counts. The kernel adds a correction to the projected query, key and value outputs. Undo detaches the sidecar and clears the branch. The shared checkpoint has no write binding in this shader. This tests external specialization, not in-place arithmetic. The [session](run.mjs) charges restoring history and repairing a committed turn separately.

The [grader](referee.py) and [author](author.json) supplied identical search decisions and integer targets independently. The [ordinary parser](plain.py) was developed separately using the written task description. Its recorded CPU call times are local. A machine-time comparison with the physical GPU would require matched execution and preparation.
