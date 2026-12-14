# Replaying verified exits from four simultaneous Inkling adapters

From here run `bash verify.sh`. It checks the locked version of the deployment, the price files, all summary measurements and digests. It replays the allocation calculation directly from the [earlier strip counts](../phase_many/REPLAY.md), with no calls to the writer or the model. Run `WITH_TENSORS=1 bash verify.sh` for the independent command and perturbation tests on generated inputs. These require Python 3.13, NumPy, PyTorch, a little-endian CPU and a C11 compiler supporting _Float16. The initial verification by itself cannot recreate the measurements.

## Numerical replay

Provision the pinned checkpoint as in the [public run](../peft_live/REPLAY.md). Use one CPU worker with 6 GiB available. Prepare the measurements in a new directory next to the original to keep the input paths intact. All sources are fixed by lock.sh. Required remote inputs are pinned numerical data only. Never execute model-supplied code.

    set -euo pipefail
    original="$PWD"
    target=$(mktemp -d ../fleet-replay.XXXXXXXX)
    cp *.py *.c *.sh LOCK.sha256 PLAN.md "$target/"
    cd "$target"
    export MODEL=/path/to/inkling-2-mini-text-bf16-af32
    source setup.sh
    python3 -B labels.py
    cmp decoder.bin "$original/decoder.bin"
    bash lock.sh |cmp - LOCK.sha256
    nice -n 10 python3 -B test_fleet.py
    nice -n 10 python3 -B -u deploy.py
    python3 -B assess.py >verdict.json
    python3 -B compare_archive.py "$original/archive" archive

For the measurements provider.py in phase_fourth supplied the 144 starting matrices from another CPU by a pipe. In that configuration use `--pipe` on the receiving end. The receiver checks exactly the same source and numerical digests. Neither the checkpoint matrices nor the public numerical adapters are written to disk. Only the initial data acquisition needs those external sources. The output directory contains hashes, timings, counts and squared errors. Floating point totals and wall time can depend on the host, compiler and NumPy. Digests must match exactly.

## Active boundaries

For every exit from a nonempty state the program starts reader.py in a separate process with a pipe containing only the active arrays. It receives neither the mask nor any activation or base copy. It is given the fixed layout and tables. Output can be large, including the full recovered adapter stream. This is working memory. In the parent, a read-only sizing pass recovers original strips as needed. Preflight repeats this work, encodes, verifies all emitted labels, checks BF16 casts and forms the expected array digests. Repeat the deterministic computation a third time to commit without a full duplicate. This is single-writer validation in a controlled process. It gives no crash-atomic guarantee.
