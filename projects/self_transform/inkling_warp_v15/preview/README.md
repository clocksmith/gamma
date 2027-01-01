# Switch checks after reading a draft

**[Eight cached examples led with 52/64](RESULT.doc.jsonl)** against 45/64 for four checks applied after a single reading. The checks can be loaded and removed independently. The quality gate failed.

This open study asks whether a resident Reploid session can examine a draft once, then answer several different review questions with small independent files. It compares that design to application code, nearest examples, and four prompting strategies. Every item is fictional. No draft leaves the private session. The routine has no permission to send an answer or certify evidence.

[Task](CONTRACT.doc.jsonl) · [Prospective rules](PLAN.doc.jsonl) · [Program and data hashes](FREEZE.sha256)

## Recount before running a model

Check the recorded choices and all 19 methods with Python 3.11 or later and Node 22.

~~~sh
shasum -a 256 -c -s EVIDENCE.sha256
python3 -B regrade.py
~~~

The [kit](KIT.doc.jsonl) includes both raw sample files and can recompute all reader outputs offline. To verify the full run, extract that archive separately and point RUNS at its receipts folder. Use the same checkout, Python and Node, enable assertions and run from this directory.

~~~sh
python3 -B report.py "$RUNS"
python3 -B limits.py "$RUNS/files/all.json" | cmp - limits.json
python3 -B pack.py "$RUNS" "$NEW_DESTINATION"
~~~

## Reproduce the comparison

Start from this directory with a fresh folder, the [Step 1 prerequisites](../step1/README.md), the Reploid repository at any revision retaining commit 5ebabeb901, NumPy, and one CPU thread for linear algebra. The study builds a research copy of the runtime source. The model uses the peer's existing assets. Do not copy a checkpoint. Set the token and repository paths as in the [skill switch](../switch/README.md).

~~~sh
export VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
shasum -a 256 -c -s FREEZE.sha256
bash ../step1/rebuild.sh "$DOPPLER" "$SCRATCH"
python3 -B ../step1/repair.py "$SCRATCH/worker/doppler"
python3 -B worker.py "$SCRATCH/worker/doppler" "$REPLOID"
python3 -B prepare.py "$TOKENIZER" requests.json review "$SCRATCH/inputs.json"
cp ../step1/guard.mjs "$SCRATCH/"
python3 -B compare.py code "$SCRATCH/inputs.json" "$SCRATCH/code.json"
~~~

The three worker inputs are its self-checked source tree, inputs.json and guard.mjs. Install the same two WebGPU dependencies as in Step 1. The prompt demonstrations are labeled. The review requests have no judgments. The node process in an isolated staging directory reads no grader files. Preserve the same lease and provider checks. With the correct provider PID and MODEL location, run from that directory.

~~~sh
flock -n .device node guard.mjs desk01 0 "$PROVIDER_PID"
~~~

Keep an unmodified copy of the job's events.jsonl, monitor.jsonl, samples.f32 and health with the actual guard exit status recorded in a file named status. GPU timing is conditional on that host and its concurrent workload. Verify the two fact queries and initial history after discarding all private branches. Do not infer that a committed model answer can be undone for free.

~~~sh
python3 -B compare.py seal "$RUN" "$SCRATCH/inputs.json" "$SCRATCH/code.json" "$SCRATCH/controls.json"
python3 -B compare.py grade "$SCRATCH/controls.json"
~~~

## Only if the ordinary controls leave room

Before scoring the GPU run, we found that the frozen program calls both nearest-example votes and recurrent visits `one` and `three`. Combining the two dictionaries would silently drop two controls. [The correction](names.py) names the three neighbor votes `near1`, `near3` and `near5` in temporary copies of the locked maps and verifies that the final scorecard retains each original prediction. It also preserves which method was selected when a neighbor vote wins the mixed control. [Original inputs and code](FREEZE.sha256) and [correction hash](NAMES.sha256) remain separate. The gate, fitting, packet encoding, numeric predictions and test cases are unchanged.

Use the same worker with a new directory. Build its separate inputs with the support option below and use sequence 1 instead of 0 in the guard. The worker reads the example drafts without labels or instructions. Use a fresh output directory for learned files and preserve the hashes from the first stage.

~~~sh
python3 -B prepare.py "$TOKENIZER" - support "$SUPPORT/inputs.json"
mkdir "$FILES"
python3 -B names.py "$RUN" "$SCRATCH/inputs.json" "$TRAIN_RUN" "$SUPPORT/inputs.json" "$SCRATCH/code.json" "$SCRATCH/controls.json" "$FILES"
python3 -B compare.py grade "$FILES/all.json"
~~~

Each check has a file of its own. The reader accepts fixed-width numeric data and rejects a corrupt checksum or different checkpoint. A checksum detects accidental changes. Acceptance of any file from a peer would still need a trusted catalog and a policy for its use. The four checks use the same private record. They have no access to each other's outputs.

The 76-byte header includes the format tag, check, feature mapping, width, penalty index, intercept, model manifest hash and example digest. It precedes one or six FP32 scales, 2,304 signed bytes per vector and a final 32-byte digest. One vector costs 2,416 bytes, six cost 13,956 bytes. Four six-vector checks cost 55,824 bytes. A captured draft consumes 55,296 bytes in FP32 and the reference reader uses another 110,592 bytes for its normalized Float64 representation. A cached four-bit answer can be smaller still. The files only transfer across matching models, feature definitions and review formats.
