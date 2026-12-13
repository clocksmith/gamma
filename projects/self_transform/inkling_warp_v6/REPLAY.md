# Decision fork replay

Run `bash verify.sh` here in a full Gamma checkout. It needs Python 3.10+
with NumPy, Node and shasum. It rebuilds all learned programs in a temporary
folder with no query key, checks plans and adapter coefficients, recomputes
predictions, reruns the separate scorer and checks the device logs. This
does not independently remeasure GPU timing.

To recollect GPU data, use an idle reserved device, the approved local
checkpoint, a disposable copy of the
[v4 runtime](../inkling_warp_v4/REPLAY.md) with the v5 stream instrumentation
(v5 instrument.py and cache.py) and the v6 instrument.py applied once.
Check the manifest hashes, including the model manifest pin in header.inc.
Node v22.22.1 on Jupiter used server/native-gpu-host.js with SHA-256
`e61761ab61619a3961af69d403c240b15db61c37edfa8ab2daea22885a858dcc`.
Stage run.mjs, run.sha256, run.sh, exchange.wgsl, examples.json and
support.json in that private runtime. Use unused file names. Set MODEL and
WATCH_GPU_PID as in v4. A running provider must stay idle for the entire
run. Never stage the test key. The entry check swaps every coordinate
on a separate smoke question and verifies exact logits after reversal.

1. Run `bash run.sh base base.jsonl`, then `bash run.sh prompt prompt.jsonl`.
2. Copy base.jsonl, examples.json and support.json to a clean CPU directory
   with fit.py. Set OPENBLAS_NUM_THREADS, OMP_NUM_THREADS and
   VECLIB_MAXIMUM_THREADS to 1. Run `python3 fit.py`. Copy only plans.json
   back to the device.
3. Run `bash run.sh check check.jsonl`. Transfer prompt.jsonl and check.jsonl
   to the CPU directory with run.mjs, assemble.py and reach.py. Run
   `python3 assemble.py` and `python3 reach.py > reach.json`.
4. Freeze predictions before scoring. Run
   `python3 score.py examples.json gold.json answers.jsonl > score.json`
   on the scorer host and `python3 audit.py > audit.json`.

Every stage resets request state. The four-shot arm measures independent
fresh prefills. No claim about prefix-cache speed follows. The 24 GiB
limit is a configuration, not a measured peak. GPU times include waiting
for completion. Fitting and other host work are reported separately.
