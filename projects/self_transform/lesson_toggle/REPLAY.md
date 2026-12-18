# Reproduce the selected removal check

Public verification requires Python 3.11 or later and shasum. Run these commands in this directory. They check earlier study records, reconstruct the selection, regenerate the worker in temporary storage and verify both response logs. No model is started.

```sh
shasum -a 256 -c -s FREEZE.sha256
shasum -a 256 -c -s RESULT.sha256
python3 -B -m unittest discover
python3 -B verify.py
```

The [main verifier](verify.py) regenerates each prompt. It compares the recorded gaps, token counts and prompt hashes against both earlier studies, then checks all affected and unaffected files and recorded conversation states. The [separate grader](independent.py) reconstructs the first change in each job using the original measurement files and recounts the effects. The grader uses labels only after it has chosen the cases and checked the two execution logs.

## Physical reproduction

Use the same [CPU setup](../lesson_rewind/REPLAY.md#physical-reproduction) with the model and verifier already present. The [staging script](stage.py) creates an isolated copy of the earlier worker with one or zero examples per job. It checks byte-for-byte source pins. Each execution starts with a separate model load. For a literal replay of the two input sets run the following commands.

```sh
set -eu
umask 077
root=$(mktemp -d)
python3 -B stage.py "$root/first" live
(cd "$root/first" && bash worker.sh live)
python3 -B stage.py "$root/second" cold
(cd "$root/second" && bash worker.sh cold)
```

The first directory receives 20 one-example files as a single job dictionary and 20 requests. The second receives the same tasks with empty example lists, plus the ten visible replies. No answer key or precomputed result enters either model process. To derive new cold inputs, use a fresh copy of the study with a new evidence directory. Run `python3 -B inputs.py evidence live` before staging the first worker. Copy back its `live/out` and use `python3 -B inputs.py evidence cold` before staging the second. Save its `cold/out` too, then run `python3 -B verify.py --save`. The original result manifest applies only to the original files. Timers and their dependent hashes will differ.

The [unit tests](test_toggle.py) exercise the same session code with synthetic states, including refusals for invalid deletions and detection of changes to an active file, conversation or score. They cannot substitute for two physical runs.
