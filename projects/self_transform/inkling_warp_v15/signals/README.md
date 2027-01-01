# Optional corrections for a private review

[Study and gates](PLAN.doc.jsonl) · [Pinned material](FREEZE.sha256)

The device worker performs ordinary full-route inference. The training and consumer scripts run locally on the resulting observations. Each file is bound to the model manifest, review role and example source. A digest alone cannot establish a peer's trustworthiness. The host must approve the file digest and expected check independently.

## Reproduce on the open cases

Start with the [original preview worker](../preview/README.md) after applying its worker.py step. Set BASE to that worker's doppler directory. Use Python 3.11 or newer with NumPy, Node 22 and the original dependencies. Use new paths for SUPPORT, REVIEW, FILES and RESULTS. Record the three build and load times separately.

~~~sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
shasum -a 256 -c -s FREEZE.sha256
python3 -B prepare_worker.py "$BASE" "$SUPPORT" support
python3 -B prepare_worker.py "$BASE" "$REVIEW" review
~~~

The source closure for both is `4a65fcb27d113894265f7a6011daab0a0a7ac7930bd6ff81c237e81be9de8546`. The input hashes are `1576e0d5030fea78697d2a9f783dd5d5bec6c9cc74a15e30eec830d8b7b291c4` for fitting and `f40e3613bb7d4ba4facaa9ea3731a750ae457e1f572cfaec8867141d51b484d6` for review.

Use the [device and provider restrictions](../step1/README.md) on an available AMD peer. Stage only the derived worker, dependencies, guard and inputs. In the fitting directory check transfer.sha256, then run the following with MODEL and PROVIDER_PID set. Save the numeric exit code as status, even for a failed run. Return events.jsonl, monitor.jsonl, samples.f32, health and status. Verify their transfer checksums.

~~~sh
flock -n .device node guard.mjs desk01 1 "$PROVIDER_PID"
~~~

From the source directory verify and compile with TRAIN_RUN set to the returned directory. Freeze a manifest of every candidate file and selection.json before running the review. Run in the separate review directory with sequence argument 0 and return the same files. Set PANEL_RUN to that returned directory.

~~~sh
python3 -B verify_run.py "$TRAIN_RUN" support
python3 -B learn.py "$TRAIN_RUN" "$FILES"
# Run the review after the fitting files are frozen.
python3 -B verify_run.py "$PANEL_RUN" review
python3 -B evaluate.py "$PANEL_RUN" "$FILES" "$RESULTS"
~~~

The [file consumer](read.mjs) takes a little-endian FP32 observation buffer, the raw score gaps and the expected identities. Feed one block for early-only files or four in the original check order. Each block contains six vectors of 2,304 numbers. A packet stores a 112-byte header, one FP32 scale per vector, a signed byte per coefficient and a trailing 32-byte SHA-256. Only advice changes when a file is added or removed. The model, draft and private transcript remain unchanged.
