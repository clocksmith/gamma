# An application program written from feedback

**A separate coding session found rules that fit all 320 teaching pairs in 1,168.805 seconds.** That is agreement on material it already saw. Only the later requests test transfer.

Give the developer the same [project questions and feedback](../device/streams.sha256) in a clean context. Allow 1,200 seconds in aggregate, including writing and testing. No model access in the program. No scoring examples, later requests, criteria, independent answers or candidate code in the developer's instructions. Freeze the resulting [program](ordinary.py), [teaching check](check.py), [output](checks.json) and [elapsed time](timing.json) before computing its later decisions. The wall clock includes the coding session. It does not measure the remote resources used to generate the code. The program's source is shared across jobs. The total prep time satisfies a pooled budget, with no guarantee of 60 seconds on each individual family. This is a batch competitor for later accuracy, without online predictions during learning.

On a machine with Python 3.11 or newer, from the parent directory, run these commands with a fresh output path.

```sh
shasum -a 256 -s -c ordinary/FREEZE.sha256
python3 -B ordinary/replay.py "$STREAM" "$OUT"
```

The [runner](replay.py) checks all four inputs and the timing arithmetic, runs the program in stream order, checks the teaching results and repeats in reverse order. The program receives only a job ID and text. Compare the exact answer digest. Collect fresh process time and memory, which depend on the machine. Count each project and both together under the [common score](../labels/score.py). Grade the later responses only after all competitors have filed their decisions. The code runs locally on CPU. No request timing here establishes an on-device GPU comparison.
