# Verification

Run `bash verify.sh` in projects/self_transform/inkling_warp_v2 from a Gamma
checkout with its sibling inkling_warp_v1 and inkling_cpu_v1 directories.
It needs Python 3 and Node 22. No model, network or accelerator is needed
to verify the recorded results. The independent scorer checks JSON and
paired decisions. The exporter validates the GPU deployment before handing
predictions to the scorer. Run the case generator in a disposable copy of
fresh to reproduce the two input files. The generation scripts
`python3 -B mechanism.py` and `python3 -B diagnose.py` reproduce the
standalone runners from v1. The test `node test.mjs` compiles packets in
memory and compares them with packets.json.

## Hardware replay

Use only an isolated scratch environment following the [pinned GPU
instructions](../inkling_warp_v1/REPLAY.md) with the same model, chat
configuration, sibling adapter files and instrumented private Doppler
installation. Keep the live provider idle check and DRM guard enabled.
Set MODEL to the local verified model directory and WATCH_GPU_PID to the
live Reploid provider PID. Never run the editor in that process.

* For the fresh test, copy the v1 confirm.mjs, launch_fresh.sh, WALK.sha256,
  walk.mjs and fresh/choices.json into a clean runtime directory preserving
  paths. Use v2 DEPLOY.sha256 and fresh/prompts.jsonl. Do not put answer
  keys there. Run `bash launch_fresh.sh`. On provider interruption, keep
  completed rows and resume after verifying hashes and idle conditions.
  The archived first segment is the first 113 lines of fresh/responses.jsonl
  including 108 predictions. Its digest is in checkpoint.sha256.
* For the CPU diagnostic, populate the filenames in CPU.sha256. The v1
  first directory supplies verified.json and strict-range-string data,
  inkling_cpu_v1 supplies cpu.py and expert.c, and inkling_warp_v1 supplies
  tail_probe.py. Run `bash cpu.sh > matched.jsonl`. The failed initial
  log under interrupted is excluded.
* For inverse replay, copy the listed INVERSE.sha256 files plus its manifest.
  Run `bash bounded.sh inverse inverse.jsonl`. Never splice partial runs.
  Reploid interrupted the first attempt after 19 writes. Its log remains in
  interrupted. The complete run starts again from a new model load.
* For the factorial and quote probes use DIAG.sha256 and its files alongside
  the runtime. Run `bash bounded.sh diagnose diagnose.jsonl`. Only the
  strict specialist is used. Preserve completed outputs on provider use.
  The four-digit IDs encode template, carry, system and representation
  in that order. The last two bits range from 00 (original instruction
  and JSON) to 11 (new instruction and prose).

The receipts establish equality only for the tested software, hardware and
inputs. Lattice regeneration depends on stable prefix activations, rounding
and an unchanged tokenizer. The demonstration text is recoverable from
the packets. Use only shareable inputs.

For the original inverse and factorial launches, use the exact launcher
and manifests under launch-v1, copied into the runtime root. Only the
dispatch case for an additional diagnostic and its output-path guard
changed afterward. The JS, data and check thresholds for the earlier
runs are identical. The factorial process stopped on provider use after
53 answers and resumed with the same files. Its first 66 lines hash to
eba1522a368f33c58ef9e9d57a010fc3b899b3cd6365328ea0a3d6f9abe9d03b.

For the calibration experiment use the top-level bounded.sh and
PROTECT.sha256 dependencies. Run `bash bounded.sh protect protect.jsonl`.
The builder `python3 -B protect.py` derives the source and controls from
the factorial runner and v1. No served weights are edited.
