# Independent decision files

**120 out of 120 removal checks repeated the same answer and exact score on the same observations from two practice jobs.** Those checks remove one decision file from the evaluator's input. They cannot establish how a prompt containing that project's prior examples changes on removal. The device comparison rebuilds those histories separately.

Use [the extraction instructions](REHEARSE.md) for each presentation except the two-step reply. Run [the tests](test.py) and the [frozen comparison](FIT.md) in two separate processes. Use new directories. Do not share private model weights, observations or files computed from them. From the parent directory run

```sh
shasum -a 256 -sc readout/FIT.sha256
python3 -B readout/test.py
python3 -B readout/learn.py learn "$SPLIT" "$PRIVATE/allowed.raw" "$NEW"
pin=$(shasum -a 256 "$NEW/lessons.json" | cut -d ' ' -f1)
python3 -B readout/learn.py predict "$SPLIT" "$PRIVATE/allowed.raw" "$LATER" "$NEW" "$pin"
```

The [model](model.py) contains no request text. The [runner](learn.py) binds the lesson to the checkpoint rows, job, role, representation, answers in that role and its observed states. A fitting record includes all earlier decisions as well as every file and revision digest. Each decision reads the file again and checks its expected length, checksum, approved hash, address and contents. File replacement uses a private single-writer directory. This is a development test. It does not implement a multi-writer or crash-safe registry.

Tests train and reload 35 variants with made-up observations, invert a partner's labels and change its independent observations, reject swapped and damaged files, verify that the final label cannot affect its prediction, and check behavior with one file physically missing. Practice used all 39 configurations on two toy families from Doppler before the stream was scored. Later replay must match answers and score hashes on the original runtime. The timing and memory fields vary on replay.
