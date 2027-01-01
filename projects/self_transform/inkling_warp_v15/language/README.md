# Conversational CI policy switches

This open development comparison puts conversational change requests through [Reploid's chat scheduler](https://github.com/clocksmith/reploid/blob/5ebabeb901091d5a8d2732bb0c283b563eb1f76d/packages/reploid/src/chat/scheduler.js) on a disposable physical Doppler worker. One local session runs the model and owns its caches. No public endpoint, production account, CI action or model update is involved.

[Predeclared comparison](PROTOCOL.doc.jsonl) · [Request pairs](requests.json) · [Independent rules](referee.py) · [Code rival](ordinary.mjs) · [Source checksums](CONTROL.sha256)

## Regrade without a GPU

[The original planner got 113 of 128 decisions right](RESULT.doc.jsonl). The revised parser then [failed on seven of 32 new requests](followup/RESULT.doc.jsonl). All inputs here are fictional. Use Python 3.11 or later with tokenizers and Node 22. To run the interactive comparison, open the generated HTML in a browser. It runs the two ordinary parsers locally. Model answers appear only for the original measured text and defaults. Nothing launches a job or sends user input.

~~~sh
shasum -a 256 -c RESULT.sha256
python3 -B verify.py
(cd followup && python3 -B score_control.py)
python3 -B desk.py /tmp/inkling-policy.html
~~~

## Reconstruction

Start in this directory with an unused staging directory, a separate temporary scoring folder and the original repository objects present. Requirements match [Step 1](../step1/README.md). The operator supplies the tokenizer path, the Doppler and Reploid checkout paths, and the existing model. Keep the evaluator and keys off the inference host.

~~~sh
shasum -a 256 -c CONTROL.sha256
mkdir "$SCORING"
cp requests.json labels.json referee.py "$SCORING/"
python3 -B "$SCORING/referee.py"
cmp author.json "$SCORING/judge.json"
bash ../step1/rebuild.sh "$DOPPLER" "$SCRATCH"
python3 -B ../step1/repair.py "$SCRATCH/worker/doppler"
python3 -B pack.py "$TOKENIZER" requests.json "$SCRATCH/inputs.json"
python3 -B assemble.py "$SCRATCH/worker/doppler" "$REPLOID"
cp ../step1/guard.mjs "$SCRATCH/"
~~~

Check input SHA-256 `e508adbe601c07cc1e5ecb46caa7e10c28d8bed49004eb1fce7d8478e7a9833a` and 3,415-file worker list SHA-256 `e878e48f28335a2c79f5d3c5141ded205a510fc257dab55d571a633bb207829a`. Use the AMD service guard and provisioned dependencies from Step 1 in a fresh root. With the GPU lease, the original production PID and the model location confirmed, run `flock -n .device node guard.mjs desk01 0312 "$PROVIDER_PID"`. Do not point a test at the production inference service.

A cold attempt records decision time separately from the checks that follow it. Only the warm repetitions count in the score, with full logit digests checked against the first cold decision of every branch. The measured worker includes synchronous GPU completion, ordinary prompt serving and application parsing. The independent rule annotations stay outside the worker.
