# ST14 reproduction

## Receipts only

From this directory in the Gamma checkout, run `bash verify.sh` with Python 3.10+ and `shasum`. It checks file hashes, the development task generator and the three commands below. The second command independently evaluates saved trees. The last recomputes counts, lineage, restoration and clocks from the receipts. Replaying private generations and remeasuring time require the runtime below.

~~~sh
python3 -B smoke.py
python3 -B trees.py
python3 -B report.py | cmp - TABLES.md
~~~

The holdout has no role in this procedure. No archived holdout from an earlier study is needed. Model strings, call data and private keys stay off Git. Development prompts and answers for the Hemlock exercise are generated from [tasks.py](tasks.py).

## Matching CPU runtime

The reference host used six CPU threads, Python 3.14.4, Torch 2.11.0+cu130, Transformers 5.6.2 and GCC 15.2.0. GPU visibility was disabled. The existing local checkpoint is described in [the v12 service notes](../inkling_warp_v12/service/REPLAY.md). The full public teacher comes from the [v12 language registry](../inkling_warp_v12/languages/languages.json). Use provisioned copies. MODEL is the checkpoint directory, LANG_FILES is the directory containing the existing pinned public tensors, PYTHON_BIN is the absolute path of the Python interpreter. No model download occurs.

On the scoring host, set STUDY to the absolute path of projects/self_transform. Set RUN to a private fresh directory. Use an independent model host with the same study sources for numerical execution. Only training and validation prompts and answers and **unlabelled** development prompts go into the model's data directory. Do not transfer any reserved inputs or any development answer key.

~~~sh
umask 077
cd "$STUDY/inkling_warp_v14"
mkdir "$RUN"
python3 -B tasks.py "$RUN/data" | cmp - TASKS.sha256
~~~

On the model host, copy the v14 source directory as "$RUN/inkling_warp_v14" and the pinned [v13 C file](../inkling_warp_v13/bhl.c) and [v13 Python module](../inkling_warp_v13/st13_bhl_adapters.py) under "$RUN/inkling_warp_v13". The already-scored synthetic and development receipts are irrelevant to training except where used to verify an input hash or reproducing a particular earlier fit. The task author and reference keys are unnecessary. For the host's private data directory, the only five required files are train-prompts.json, train-answers.json, validation-prompts.json, validation-answers.json and dev-prompts.json.

From an existing full source tree, [service.sh](service.sh) reconstructs the v12 helpers without launching any earlier study. Set MODEL, PYTHON_BIN and BLAKE to absolute paths. BLAKE points to the pinned Doppler src/storage/blake3.js module used by Node. The build independently verifies all 282 shards against the model manifest and matches the [original verification receipt](../inkling_cpu_v1/receipt/verified.json). A clean build on the original host matched eleven [build inputs](BUILD.sha256), 41 [service files](SERVICE.sha256) and the combined C library. The manifest includes native binaries and is host-specific. Different hashes indicate a new numerical replication. If the original staged CPU runtime is already available, use that directory as IW12_SERVICE.

~~~sh
export IW12_SERVICE="$RUN/service"
bash "$STUDY/inkling_warp_v14/service.sh" "$IW12_SERVICE"
cd "$RUN/inkling_warp_v14"
source cpu.sh
sha256sum -c --quiet REF.sha256 BUNDLE.sha256 FIT.sha256 CONTEST.sha256 COVERAGE.sha256 STABILITY.sha256 DIRECT.sha256 VOCAB.sha256 RESULTS-A.sha256
gcc -std=c11 -fopenmp -pthread -march=native -O3 -shared -fPIC -Wall -Werror -Wextra bundle.c -lm -o ../bundle.so
"$PYTHON_BIN" -B reference.py ../check --check
~~~

## Per-stage commands

Run in a persistent shell on an idle host. The one-off jobs use fresh output directories and preserve standard error, the JSON lines stream and the return code. Run one at a time. The reference script verifies the staged runtime, numerical checkpoint, CPU logits and full model stamp. In this comparison the activation fits ran only on the saved X and delta pairs from the verified teacher. The full generation run consumes the eight saved packets. A fresh fit is not used to change the anchors of a later run.

~~~sh
record_stage() {
    local dir="../$1" rc=0
    shift
    mkdir "$dir" || return 1
    nice -n 10 "$PYTHON_BIN" -Bu "$@" > "$dir/events.jsonl" 2> "$dir/log" || rc=$?
    printf '%s\n' "$rc" > "$dir/status"
    return "$rc"
}

record_stage teacher02 reference.py ../teacher02
record_stage integrity01 integrity.py ../bundle.so --full
record_stage fit01 fit.py ../teacher02 ../fit01
record_stage contest01 contest.py ../teacher02 ../fit01 ../contest01 ../bundle.so
record_stage coverage01 coverage_check.py ../coverage01
record_stage stability01 stability.py ../teacher02 ../bundle.so
record_stage direct01 direct.py packets ../direct01 ../bundle.so
~~~

For the separate L11 synthetic diagnostic use `screen.py` with the pre-existing ST13 atomic library recorded in [screen.jsonl](screen.jsonl). The same C function is built into bundle.so. The binary hashes will differ if that library is substituted.

To repeat the call diagnostic set CALLS to the original private ST13-C working folder on each host. The model host needs only st13c-worker-inputs.json and the two named out-dev parameter files specified in [vocabulary.py](vocabulary.py). Run `record_stage vocabulary01 vocabulary.py "$CALLS" ../vocabulary01`. The scoring host needs st13c-worker-inputs.json, st13c-dev-keys.json and results-dev. The original 192-case sealed file is unnecessary.

## Replay the two saved instructions without training

This is a reproducibility check on the same development inputs. It cannot supply a blind score. Start from the reconstructed service and compiled bundle above. For this replay use a fresh model process with only dev-prompts.json in the data folder. Apart from the checkpoint, its only trained inputs are the two small packets in [PLAY.sha256](PLAY.sha256). It performs no fitting and loads neither the specialist nor the Hemlock training examples. The v10 runtime still opens its unrelated train.json and prompts.json at import. The separate grade uses the original outcome rule. The BF16 check makes a temporary conversion per tensor for verification and never supplies bytes to the inverse.

~~~sh
unset LANG_FILES
sha256sum -c --quiet PLAY.sha256
record_stage replay03 play.py ../replay03 ../bundle.so
~~~

Transfer the three prediction files to the independent scoring host. Confirm byte equality with the original predictions and rerun the grader. Use the base file from teacher02 and the other two from direct01. This verifies two named packets with all other resources held fixed. It does not compare independently trained replicates.

~~~sh
cmp "$RUN/replay03/base.predictions" "$RUN/teacher02/base.predictions"
python3 -B score.py "$RUN/data/dev-prompts.json" "$RUN/data/dev-keys.json" "$RUN/replay03/base.predictions" | cmp - receipts/base.score.json
for arm in rank1 wave
do
    cmp "$RUN/replay03/$arm.predictions" "$RUN/direct01/$arm.predictions"
    python3 -B score.py "$RUN/data/dev-prompts.json" "$RUN/data/dev-keys.json" "$RUN/replay03/$arm.predictions" | cmp - "receipts/direct_$arm.score.json"
done
~~~

## Independent scoring

Transfer each completed prediction file privately back to the scoring host along with the corresponding event log. Run the pinned scorer on files containing inert generated strings. It never invokes the generated functions. The task and the scorer have separate authors. The grade requires a terminated complete function and agreement at all 324 points. The translation column leaves parsable native functions unchanged.

~~~sh
python3 -B score.py "$RUN/data/dev-prompts.json" "$RUN/data/dev-keys.json" "$RUN/contest01/wave.predictions" | cmp - receipts/wave.score.json
python3 -B trees.py "$RUN" teacher02 contest01 coverage01 direct01:direct_ | cmp - receipts/trees.json
python3 -B call_audit.py "$CALLS" "$RUN/vocabulary01" | cmp - receipts/calls.json
~~~

## Initial attempts

* 4b400a768 stopped with a range refusal on the first L11 key linear fit. At 9fff96c05 the repeat recorded refused fits and verified unchanged words. The rate selection and scoring criteria stayed fixed. Two of three key trials were refused.
* The first reference job at 9b7ece06e compared the unedited logits with a truncated hash. It stopped before teacher attachment. Commit 22d7393f1 used the full existing digest and checked its length. No predictions or parameter fits from the rejected invocation entered the comparison.
* Binaries are pinned by the recorded SHA-256 and verified on the same host. Timings are specific to the host and time of execution.
* The first reconstruction stopped at model load because the service build omitted the checkpoint verification step. The second stopped before evaluating the factual probes because the prompt helper [batches.py](../inkling_warp_v11/duel/batches.py) was missing. Neither attempt generated predictions. The third used the same [pinned playback source and packets](PLAY.sha256) with both dependencies restored.
