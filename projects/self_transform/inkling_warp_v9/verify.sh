#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c FROZEN.sha256
shasum -a 256 -c EXTRA.sha256
python3 -m unittest test_judge.py
python3 dev.py | cmp - dev.json
python3 recount.py | cmp - screen.json
python3 calibrate.py | cmp - calibration.json
python3 checks.py
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
cp *.mjs build_two.py dev.json two.json programs.json ../inkling_warp_v8/{lift.mjs,fit.mjs,sin.bin} "$out/"
cd "$out"
python3 build_two.py
node retrieve.mjs > demos.json
for f in *.mjs;do node --check "$f";done
node test.mjs
cd - >/dev/null
cmp "$out/demos.json" demos.json
(cd switch && shasum -a 256 -c plan.sha256)
cp switch/{make.py,hash.in} ../inkling_warp_v8/bundle.wgsl "$out/"
(cd "$out" && python3 make.py)
for shader in bundle_conjugate merkle_sha256; do cmp "$out/$shader.wgsl" "switch/$shader.wgsl";done
shasum -a 256 -c basis/PLAN.sha256
shasum -a 256 -c quads/plan.sha256
shasum -a 256 -c quads/score.sha256
(cd quads && python3 -m unittest test_quadjudge)
(cd "$out" && python3 "$OLDPWD/quads/generate.py")
for s in train validation;do for kind in cases key;do cmp "$out/$s-$kind.json" quads/$s-$kind.json;done;done
python3 basis/audit.py |cmp - basis/joint.json
python3 basis/report.py |cmp - basis/README.md
python3 quads/certificates.py
bash quads/receipt.sh
