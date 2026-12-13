# Replaying the four optimization settings

This procedure uses the three public decision tables from [v10](../../inkling_warp_v10/). All twelve endpoints were committed to a single manifest before this run scored those known validation cases. The original results were already public. This is an optimization diagnostic.

## Audit with the saved results

Run `bash verify.sh` from this directory with Python 3.11 or later and shasum. Add `WITH_TENSORS=1` to run the PyTorch tests. No model is needed for the audit. The [independent score](score.py) takes the fitting and validation keys, the original responses, and two files of new margins. [audit.py](audit.py) verifies the order of training, the schedules, the three-step byte comparisons, every new factor file, the fit and validation boundaries, and costs. Running [the attribution check](../attribution/) also recomputes the component losses by a separate route.

* [trace.jsonl](trace.jsonl) includes the pre-update scores in each of the 300 updates. The index starts at zero. The new forward after update 25 supplies the reported endpoint.
* [fits.jsonl](fits.jsonl) contains 288 margins on 24 historical fitting cases at three checkpoints for each of four settings. [results.jsonl](results.jsonl) contains 256 validation margins from the 64 existing cases.
* [params/sha.json](params/sha.json) pins twelve uncompressed rank-four adapters. For each of layers 11, 17 and 23 in order the file contains an input matrix of shape (4,3072), then an output matrix of shape (2304,4), all row-major little-endian float32. A joint request uses the separately fitted Intake and Appeal adapters.

## Execute with the original model

Use a fresh empty working directory on a Linux host with the verified Inkling 2 Mini text shards, the CPU runtime requirements from [prepare.sh](../prepare.sh), and free memory as specified in the [plan](PLAN.md). Set STUDY and MODEL to absolute paths before entering the empty directory.

```sh
export STUDY=/path/to/gamma/projects/self_transform
export MODEL=/path/to/inkling-2-mini-text-bf16-af32
export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES=''
src="$STUDY/inkling_warp_v11/revisit"
bash "$src/replay.sh"
cmp "$src/params/sha.json" params/sha.json
cmp "$src/fits.jsonl" fits.jsonl
cmp "$src/results.jsonl" results.jsonl
```

The recorded host was an AMD Ryzen AI Max+ 395, Linux 7.0.0-43-generic x86-64, Python 3.14.4, GCC 15.2.0, PyTorch 2.11.0, NumPy 2.4.4 and tokenizers 0.22.2. The wrapper constrained CPU math to six threads and made the GPU unavailable.

The replay checks strict byte parity with the original three-step factors before continuing each ordinary fit. The original CPU and libraries matter. A numerical difference on another runtime is a replication discrepancy to report. Timing and peak RSS are inherently run-specific.

The Mac and Jupiter replays differed in one mean loss. For the decaying schedule on Appeal at update three, Python returned 0.7094499350536196 on the Mac and 0.7094499350536198 on Jupiter, adjacent binary64 values. [recount.py](recount.py) reports differences of one unit in the last place for mean loss only. Any difference in an ID, count, decision, cutoff or gate fails the audit. The original Jupiter verdict is preserved.
