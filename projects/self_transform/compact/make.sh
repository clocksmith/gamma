#!/bin/bash
# Both converters on Jupiter, beside other work. MODEL is the checkpoint folder and DOPPLER a Doppler checkout. Run from the folder that holds them.
set -uo pipefail
umask 077
: "${MODEL:?}" "${DOPPLER:?}"
code="$DOPPLER/src/converter/quantizer.js $DOPPLER/src/formats/q4k-dequant.js"
echo "ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17  $MODEL/manifest.json" | sha256sum -c --quiet || exit 1
sha256sum $code nvfp4.py make_experts.py make_dense.mjs > made-by.sha256
limits="--user --quiet --collect -p MemoryMax=2G -p MemorySwapMax=0 -p CPUQuota=100% -p Nice=19 -p IOSchedulingClass=idle --working-directory=$PWD"
systemd-run $limits --unit compact-experts --setenv=OPENBLAS_NUM_THREADS=1 --setenv=PYTHONDONTWRITEBYTECODE=1 bash -c "python3 -u make_experts.py '$MODEL' experts > experts.log 2>&1; echo \$? > experts.status"
systemd-run $limits --unit compact-dense bash -c "node make_dense.mjs '$DOPPLER' '$MODEL' dense > dense.log 2>&1; echo \$? > dense.status"
