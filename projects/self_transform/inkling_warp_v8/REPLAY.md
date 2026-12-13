# Reproducing the development study

Run `bash verify.sh` in this folder with Node 22, Python 3.10+ and
shasum. This recounts development decisions, fits, checks the recorded
state transitions and verifies the files. It does not remeasure time,
the GPU or derivatives. The holdout is not needed. SEALED.sha256 lists
the external author's hashes. Its 72 questions and keys remain outside
the project. SCORER.sha256 separately identifies the external scorers.
The sealed scorer requires all sixteen questions per skill. The
development scorer is a separate program for eight per skill.

## Device reproduction

Use fresh directories and unused log names. Never point patch.py at
the live service. The user-provisioned model is required. On the approved
Jupiter WebGPU host the paths and service guard follow the
[previous protocol](../inkling_warp_v7/REPLAY.md). Work only when
the service is idle. No checkpoint writes, provider changes or
external training are required.

1. Use the v7 instrumented runtime with runtime.sha256. Copy screen.sh,
   screen.mjs, screen.sha256 and cases.json into a private directory.
   Export MODEL and WATCH_GPU_PID. Run `bash screen.sh base raw1.jsonl`
   and `python3 screen.py`. Keep the original screen record for a
   byte-pinned replay. Recollection changes timestamps, so generate a
   new private manifest when using the new log. Never revise thresholds.
2. In a second, independent local copy of that runtime verify
   runtime.sha256. Run patch.py once and verify patch.sha256.
   The shared schedule must originally hash to
   800c64e60908351f159c11532ac380761b73d29deffd68c446e12427642ba936.
   The changes add a layer-23 cutoff for repeated inference and allow
   a fused dot product on the actual code buffer. Rebuild the entry
   points in the Gamma tree with `bash build.sh`, `bash build.sh study`
   and `bash fused-build.sh`. Stage the checked files listed in each
   manifest. The optional native adapter uses local PEFT weight bytes.
   No download is made.
3. On the idle device run `bash smoke.sh check s3.jsonl`. Inspect the
   complete log before `bash study.sh check d1.jsonl`. This is a
   single resident process from original scoring to Q16 conversion,
   fitting, 100 transitions, inference and final verification. The
   primary run logs every intermediate state. For the original two
   startup attempts see early/. Service activity stopped s1 during
   loading. A missing JS binding stopped s2 before writing. The
   corrected smoke source and both source hashes are retained.
4. For CPU sensitivity analysis, after closing the GPU study, stage
   the pinned cpu.py and expert.c of inkling_cpu_v1 and tail_probe.py
   of inkling_warp_v1 with the recorded fitting tensors in the same
   private workspace. Run `bash jvp.sh d1.jsonl slopes.json` with
   CPU PyTorch, tokenizers and OpenMP. offline.mjs regenerates the
   quantized projection and all packet targets from disk. Its dense
   arrays belong only to this subsequent offline audit. They did not
   exist as backups during native switching. Each trailing tensor
   is bound by a SHA in the main device record. Recreate these temporary
   files on device by rerunning the study. The small CPU derivative
   measures binary loss along the positive integer displacement in
   a floating-point approximation, separately from live sign selection.
5. To repeat the second timing test, copy the completed primary log
   to origin.jsonl and run `bash fused.sh check f1.jsonl` in the private
   runtime. The trace SHA and each target digest must agree. This
   is a separate cold process and cannot replace a failing primary
   result. Summarize with replay-transaction.py and use verify.sh as
   the reference for file names and argument order. The GPU counters
   include guard activity where the timers enclose it. Times are
   individual observations on one shared host.

The independent author used only the task contract. The development
questions and gold were created locally. The screen was frozen at
10caa31bc. Study code and the first complete GPU smoke are at be2ad438a.
The supplementary timing test was pinned at 701311c79 before the
primary 100-transition trace finished. It addresses readback cost
observed in the smoke. Report both attempts. Independent scripts
verify the logs and decisions. This is not an independent GPU rerun.
