#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1
shasum -a 256 -c RECEIPT.sha256
bash lock.sh|cmp - LOCK.sha256
python3 -B certify.py
if test "${WITH_TENSORS:-0}" = 1; then
    path=$PWD
    out=$(mktemp -d)
    cleanup_profiles() {
        for f in profile2.bin profile3.bin profile4.bin profiles.json;do
            if test -f "$out/out/$f";then unlink "$out/out/$f";fi
        done
        if test -L "$out/phase_four";then unlink "$out/phase_four";fi
        if test -d "$out/out";then rmdir "$out/out";fi
        rmdir "$out"
    }
    trap cleanup_profiles EXIT
    mkdir "$out/out"
    ln -s "$path/../phase_four" "$out/phase_four"
    (cd "$out/out";export PYTHONPATH="$path/../phase_four";nice -n 10 python3 -B "$path/profiles.py" > profiles.json)
    for f in profile2.bin profile3.bin profile4.bin profiles.json;do
        cmp "$out/out/$f" "$f"
        unlink "$out/out/$f"
    done
fi
