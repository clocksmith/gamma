# Reproduction

## Verify and rescore without a model

From this directory, run the following with Bash, shasum and Python 3.11 or newer. No checkpoint or network is required. The optional tests require PyTorch and NumPy and generate their own inputs. They include an independent calculation of the conditional minimizer, full-size decoding, inverse and preflight failure tests. The scorers check the previously measured hashes and recompute the metrics. To regenerate the actual activations, use the next procedure.

    bash verify.sh
    WITH_TENSORS=1 bash verify.sh

## Repeat with the checkpoint

Use an empty private scratch directory outside this repository. As in [the original live comparison](../peft_live/REPLAY.md), set STUDY to the absolute path of projects/self_transform and MODEL to the directory of the pinned converted checkpoint. Use an authorized CPU host with sufficient memory and the original numerical stack. Acquisition reaches the pinned public data files on Hugging Face. It never imports code from them. The common base is row quantized. Before evaluation, the locked source, input and procedure digests must pass.

    src="$STUDY/inkling_warp_v11/phase_response"
    bash "$src/capture_stage.sh"
    bash taps/capture_start.sh --public-factors
    python3 -B check_capture.py --local |cmp - checks/verdict.json

This creates checks/ with the 20 input digests, twelve output checks, coverage and timings. It also creates a private cache/ with the gated inputs. Use the cache with the corresponding checks/ only. Keep the source checkout free of the cache and any generated weights. For example, point a separate source checkout at an independent run of the same acquisition using a scratch copy of the phase_response directory with its checks/ replaced by that run. The numerical worker checks these metadata before fitting, and checks the digest of each tensor at first use. The acquisition verifier reads raw arrays only for integrity.

## Refit each arm

Use another empty directory for the new measurements. From the source directory set STORE to its absolute path and CACHE to the path of the newly produced cache. Use the same environment for exact replay. The original experiment supplied only seven projection arrays to the Mac on a private pipe and fetched the nine pinned files again. If using the same filesystem as the model, omit the pipe and use the same MODEL. Each file is verified against the header and payload hashes. The wrapper limits mathematical libraries to a single worker.

    export PYTHONPATH=../complex_budget:../complex_turn:../complex_lora:../peft_live:../peft_check:../duel
    export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
    shasum -a 256 -c FIT.sha256
    nice -n 10 python3 -B -u run_response.py --public-factors --cache "$CACHE" --out "$STORE/measured"
    python3 -B score_response.py "$STORE/measured" > "$STORE/verdict.json"

To run across machines, have the projection host invoke python3 -B matrix.py SITE --pipe for 11, 17, 23, 5, 12, 15, 21 in that exact order. Send the concatenated stdout bytes to the above fitting command with --pipe. Keep stderr separate. The worker commits the calibration score and hashes to measured/selection.json, then reads the shifted inputs. Only the selected family enters the primary comparison. No weights or input activations need be published.

Floating-point arithmetic, SVD signs and nearly equal finite-code costs may vary by library or machine. Prior deployment hashes are enforced in the fitting environment. A changed hash is a reproduction discrepancy. Never relax it silently. Use the checked-in measurements to recompute the published decision, and compare a new run by digest and itemized errors. Execution times, RSS and digests whose inputs include timing records can differ.
