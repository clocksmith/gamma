# Replaying the 32-call screen

The [data vetoes](PLAN.md), [stronger outside comparison](FROZEN.md) and [rank gate](RANK.md) apply to this experiment. The grading unit is one complete English call. The command text remains inert. Do not execute any generated command. There is no test-set run in these instructions.

## What can be checked without a model

Run `bash verify.sh --outside` here to rebuild the twelve outside scores from committed output summaries, check the two locks and try damaged decisions. On a completed run, use `bash verify.sh` to additionally verify the chronological log, step schedule, fitted files, gradient-energy arithmetic, teacher-forced correctness, retrieval groups, token counts, retained probes, score ledgers and gates. Set WITH_TENSORS=1 for independent Gram-matrix spectra from the serialized factors, additional rejection tests and codec checks. The default verifier uses Python 3.11 or newer plus shasum. Tensor checks need CPU PyTorch and NumPy.

The public summaries contain hashes and correctness masks. They cannot establish that the model emitted a particular string by themselves. Recompute from the checkpoint and the public corpus to audit the generation. All original case IDs in this experiment come from one training partition of [MASSIVE](https://arxiv.org/abs/2204.08582). Attribution, license and modifications are in [PLAN.md](PLAN.md). There are no generation traces from the 192 reserved cases.

## Source and split

Use the [pinned CPU environment](../../inkling_warp_v11/duel/REPLAY.md), with the checkpoint already provisioned, and the original [MASSIVE 1.1 archive](https://amazon-massive-nlu-dataset.s3.amazonaws.com/amazon-massive-dataset-1.1.tar.gz). Set STUDY to the absolute path of projects/self_transform, MODEL to the Inkling model directory, ARCHIVE to the archive file and WORK to an empty absolute scratch directory. The CPU worker uses Linux, GCC, OpenMP and six threads. Include tokenizers, NumPy, SciPy and scikit-learn for preparation, outside fitting and scoring. The learner is CPU PyTorch. Software versions are recorded in the run logs and the outside metadata.

~~~sh
set -euo pipefail
umask 077
d="$STUDY/inkling_warp_v12/slot_calls"
t="$MODEL/tokenizer.json"
cd "$WORK"
mkdir data outside
python3 -B "$d/slot_data.py" "$ARCHIVE" "$t" data |cmp - "$d/slot-layout.json"
python3 -B "$d/call_schedule.py" --layout "$t" data/slot-inputs.json "$d/input-proof.json" |cmp - "$d/schedule.json"
python3 -B "$d/replay_stage.py" worker data/slot-inputs.json
~~~

The split creator walks all three partitions to compute the commitment and writes raw records for fit and development only. It omits development targets from slot-inputs.json. Keep slot-judge.json off the experiment worker. Do not substitute a new test split if a veto triggers.

For precise accounting, the original worker also held the public slot-layout.json with development action names, field names and answer hashes for preparation. The frozen feature code used only its input digest, cap and tokenizer digest. The training program uses the reduced input-proof.json and the input file. It never reads the development label index. No claim of a physically isolated development set follows. For replay, the staging tool supplies only the three required fields for both operations and substitutes a checksummed list of the actual runtime dependencies for the original longer chain of unrelated experiment files. The model, fitting, generation and scoring functions are unchanged. The [source table](replay-sources.json) identifies all imported code and input dependencies, including the old CPU harness and the reference for checking the original logits.

## External veto

~~~sh
cd "$WORK"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 RAYON_NUM_THREADS=1
python3 -B "$d/slot_words.py" data/slot-inputs.json "$d/input-proof.json" "$t" outside
(cd worker && bash slot_calls/collect.sh --features)
cp worker/slots-out/features.json outside/
python3 -B "$d/slots_outside.py" data/slot-inputs.json "$d/input-proof.json" "$t" outside worker/slots-out > outside.list
for tag in words-words $(cat outside.list); do
  python3 -B "$d/slot_score.py" outside "$d/slot-layout.json" data/slot-judge.json "$t" "$tag" >"outside/$tag-score.json"
done
python3 -B "$d/call_schedule.py" --veto outside "$d/slot-layout.json" >replayed-veto.json
python3 -B - "$d/veto.json" <<'PY'
import json,sys
a,b = (json.load(open(k)) for k in [sys.argv[1],'replayed-veto.json'])
for k in ('eligible','strongest','whole','inputs'):
    if a[k]!=b[k]: raise ValueError(k)
for k,q in a['arms'].items():
    for field,v in q.items():
        if field not in ('compute','features') and b['arms'][k][field]!=v: raise ValueError((k,field))
if b['eligible'] is not True: raise ValueError('outside veto')
PY
~~~

The first lexical procedure was run separately and disclosed before the stronger outside protocol. The twelve outputs of that second step were committed before scoring them. A local attempt to start the feature-based stage before the cache copy finished failed on its array dimensions. It produced no fitted prediction file. The complete copy passed the two segment digests and size check before the recorded fit. Keep the 30,265,344-byte raw feature file and generated token files private to the replay.

## Six ranks

Only proceed after reproducing the outside check. The [original training process](INTERRUPTION.md) completed all six fits before its decoder refused the first 16-item batch. The archived evidence has two logs. Use `bash verify.sh` for that evidence. To reproduce the numerical test without the interruption, use the corrected 16-row cache throughout in a fresh directory. This uses the same schedule, step-96 rule and thresholds. The derived cache leaves sequence length unchanged. Verify the working directory before launching a long numerical run.

~~~sh
cd "$WORK"
cp "$d"/{RESTART.sha256,FROZEN_FITS.sha256,resume_evaluation.py,restore.sh,replay_complete.sh} worker/slot_calls/
(cd worker && bash slot_calls/replay_complete.sh)
python3 -B "$d/judge_calls.py" worker/slot-ranks data/slot-inputs.json data/slot-judge.json "$t" judged
mkdir slot-ranks
cp worker/slot-ranks/*.json worker/slot-ranks/*.bin worker/call-log.jsonl judged/*.json slot-ranks/
PYTHONPATH="$d" python3 -B - <<'PY'
from pathlib import Path
from audit_rank import recount
from rank_table import main
main(recount(Path('slot-ranks'),arrays=True))
PY
~~~

On the original run the judge operates after all rank files and all output commitments have been frozen. It checks the private sequence digests per batch and as a whole before parsing. Each complete call must also pass a separate canonical-string comparison. The verifier reconstructs the indicators from ordered argument hashes and reports rank 32 relative to every control. Within-run equality checks concern the base checkpoint and its readouts. CPU math libraries, thread scheduling and hardware can affect generated sequences or fitted factors across machines. The first test is whether independently computed task results and decisions agree. Clocks need a matched rerun.

A rank file begins with RA12, version 1, rank, two zero bytes and eight bytes identifying the model manifest. It stores the FP32 input and output factors in that order at sites 11, 17 and 23, then SHA-256 of the preceding bytes. Layout is little-endian row-major. An unmerged adapter needs 64,512 bytes per rank plus 48 bytes of framing. Its rank is the declared factor dimension. The realized singular spectrum is computed independently after fitting. The learner never alters base parameters. Exact recovery here checks that attaching and clearing overlays leaves no side effects. It does not prove the inverse of an in-place edit.
