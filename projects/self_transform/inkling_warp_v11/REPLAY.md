# Reproduction

Run the following from projects/self_transform/inkling_warp_v11.

```sh
bash verify.sh
```

This receipt check does not load the checkpoint. It uses Python 3.10+, shasum and the adjacent v10 files. For NumPy and PyTorch checks also run `WITH_TENSORS=1 bash verify.sh`. Geometry verification uses Python integers and the supplied witnesses. To repeat the search with SciPy, see [geometry](geometry/README.md).

## CPU reference

Use a disposable empty directory, x86-64 Linux with AVX-512, GCC, PyTorch 2.11, tokenizers, NumPy and the pinned Inkling 2 Mini checkpoint. Set STUDY to the absolute path of projects/self_transform in a full checkout. Set MODEL to the directory containing the verified checkpoint's manifest.json. Verify all 282 shards against the pinned manifest before reusing the verification receipt. Use six threads and a machine with at least 50 GiB available on startup, 32 GiB of operating headroom during model execution and temporary space for file-backed packed experts. Run

```sh
bash "$STUDY/inkling_warp_v11/replay.sh"
```

The script copies sources and inputs only. It refuses an existing output directory. Model-free checks and raw hardware runs are distinct. Compare output signs, within-pair order, thresholds and costs separately. Floating margins and times can vary across CPUs. All projection derivatives are local to the routed experts. The trial does not remeasure previous GPU switching results. No sealed confirmation text, key or model training is needed for a replay of enrollment.

### Provenance

* The v10 archive experiment binds the actual saved tensors by hash and recomputes their *fitting* scores. The frozen model and v10 graph are shared with enrollment. No new optimizer step runs on those prompts.
* The v11 scorer takes only [development data](data.json) and [raw predictions](margins.jsonl). It cannot authorize unsealing. The scorer and the separate blind author worked in isolated sessions. The builder wrote the development narratives. The blind author holds the [committed files](SEALED.sha256) outside this tree.
* The factual control uses [stripped records](facts/inputs.json). It does not get the number of true events or the semantic codes. The independent scorer uses the fact annotations after inference. The lexical controls use just the fitting text and labels or fitting pair differences.
* The recurrence check uses the first two archived intake cases and fixed random factors. It does not select an update. The separate training entrypoint recalculates the development gate from raw predictions and refuses an ineligible panel. Changing the JSON verdict alone cannot open training.

The archived comparator reuses the **prior** train.json through the pinned run.py loader. In this scratch layout that file contains the old eight-example flag task, used only for the archived audit and prefix check. In the v11 screen the runner builds prompts from data.json and make.py and never calls the old fitting function. The additional factual reader uses only the stripped inputs for its case selection and prompting.

For the tensor fixtures, run `python3 -B -m unittest recurrent.test_solver` with PyTorch. The lexical comparison uses a small dense NumPy solve. Ten-decimal margins can vary in the last place across BLAS packages. Compare signs and pair statistics as well as the archived file hash. The original first control's loss logs are before each update, while the later audit measures the saved state after update three.
