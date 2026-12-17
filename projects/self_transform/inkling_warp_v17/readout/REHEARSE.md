# Recover each recorded choice

**All 64 choice positions from the five device rehearsals matched the reconstructed decision, including repeats and checks after removal.** Worst absolute score difference was 0.00001717. These are toy jobs and no new labels.

Extract the six vocabulary rows and shared final scale locally from the exact checkpoint. Do not release the model rows. For each arm use the raw device folder that passed [the original audit](../device/NOTE.md) and its original input. Keep outputs separate. From the parent directory run

```sh
python3 -B readout/rows.py "$MODEL" > "$PRIVATE/allowed.raw"
python3 -B readout/extract.py "$RUN" "$INPUT" "$PRIVATE/allowed.raw" "$NEW"
```

The [extractor](extract.py) checks the order of the six token IDs, SHA-256 of the 32,256 model bytes, per-view measurements, transcript order and every score. It separates the practice period of the stream from later requests, which have no labels in the worker. Repeat and removal choices contribute to the numerical check only. The public recordings omit the private raw model observations.
