# Recomputing the four-adapter capacity test

Run `bash verify.sh` here. This reads sizes, histograms, digests and witness costs from local files. It checks all 4,080 strips of each of 15 states and reruns the independent score calculation. `WITH_TENSORS=1 bash verify.sh` also runs the small compiled tests using locally generated examples. No fresh model access is needed for either. Verifying receipts does not prove the measured numbers came from the stated weights.

## Repeating acquisition and measurement

Use a new temporary working copy of this directory next to the same sibling projects. Provision the pinned checkpoint described in the [numerical instructions](../peft_live/REPLAY.md). Have 6 GiB available, a little-endian CPU, C11 compiler supporting _Float16, Python 3.13, NumPy, PyTorch and network access to the public numerical files. Only the project scripts run. Nothing invokes the public adapters to answer questions or execute tasks.

    set -euo pipefail
    source_dir="$PWD"
    copy=$(mktemp -d ../many-replay.XXXXXXXX)
    cp *.py *.c *.sh PLAN.md LOCK.sha256 "$copy"
    cd "$copy"
    export MODEL=/path/to/inkling-2-mini-text-bf16-af32
    bash lock.sh |cmp - LOCK.sha256
    source setup.sh
    nice -n 10 python3 -B -u serve_counts.py
    python3 -B positive_zero.py |cmp - "$source_dir/zero.json"
    cp "$source_dir/zero.json" .
    python3 -B check_added.py |cmp - "$source_dir/verdict.json"
    for x in observed/*.bin;do cmp "$x" "$source_dir/$x";done

On the actual run, [provider.py](../phase_fourth/provider.py) streamed the original checkpoint values from a second CPU host and serve_counts.py received them on standard input with `--pipe`. Every matrix is checked against the same digests for either path. The source and all four sets of public factors stay in memory. Time, reported library versions and peak memory can vary. The reference model-free audit checks the earlier 120 ordinary matrix hashes on the first seven states.

## Audit amendment

The frozen assess.py program required all 24 additional matrices to have the same digest as the conversion whenever the fourth program is inactive. Run it unchanged to reproduce the stopped first audit. It fails before calculating the movement score. The follow-up positive_zero.py reads just those 24 original sources, reproduces the exact base hash and independently computes addition of positive zero in binary64. It checks equality to changing precisely the sign bit of each negative zero. The second script check_added.py changes the 24 expected hashes accordingly, leaving all 120 earlier reference hashes, measured data, assertions inside assess.check, allocation rules and decision thresholds intact. No inferences depend on an assumption of zero-insensitive hashing. The committed verification runs this corrected check.
