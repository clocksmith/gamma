#!/bin/bash
# Run in a clean temporary directory on an x86-64 AVX512 host.
set -eu
: "${MODEL:?set to the verified Inkling checkpoint directory}"
: "${STUDY:?set to the absolute projects/self_transform path}"
test ! -e cache
cp "$STUDY"/inkling_warp_v9/{*.py,*.sh,*.mjs,*.md,*.sha256,dev.json} .
cp "$STUDY"/inkling_warp_v8/{d1.jsonl,raw1.jsonl,fit.mjs,lift.mjs,sin.bin,offline.mjs,cases.json} .
cp "$STUDY"/inkling_warp_v1/tail_probe.py .
cp "$STUDY"/inkling_cpu_v1/{expert.c,cpu.py,receipt/verified.json} .
test -f node_modules/dopplerx/src/formats/float16.js
source settings.sh item.json
sha256sum -c FROZEN.sha256
gcc -O3 -fopenmp -fPIC -shared -Wall -Werror expert.c -lm -o expert.so
node offline.mjs d1.jsonl
python3 -B tail.py
node rebuild.mjs
nice -n 10 python3 -B capture.py item.json cache > item.log
python3 -B dissect.py > audit.json
bash setup.sh
nice -n 10 python3 -B screen.py item.json fastcache > parity.log
nice -n 10 python3 -B screen.py dev.json cache > dev.log
bash check.sh
node retrieve.mjs > demos.json
nice -n 10 python3 -B screen.py demos.json cache > demos.log
bash finish.sh
python3 -B calibrate.py > calibration.json
