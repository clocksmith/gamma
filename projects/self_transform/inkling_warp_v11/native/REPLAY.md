# Reproduce the projection check

Run `bash verify.sh` in this directory for the archived hashes, agreements, loss checks and table. For the exhaustive arithmetic and signed-word tests use `FULL_ALPHABET=1 bash verify.sh` on a little-endian system with Python, NumPy, a C11 compiler and shasum. The exhaustive test does not need the model. The 232 MB stream goes directly to a hash function.

For the nine real merges use an empty working directory, the provisioned 282-shard checkpoint and a recent x86 Linux CPU with GCC and native or compiler-emulated half-precision support. Set STUDY to the absolute path of projects/self_transform, MODEL to the weight directory containing manifest.json. The identifier in projection.py is mandatory. Use the same factors as the first three-update training run.

```bash
set -euo pipefail
n="$STUDY/inkling_warp_v11/native"
cp "$n"/*.{py,c,h,sh,sha256,md} .
cp "$n"/{first,second,exhaustive,observed,side}.json .
cp "$STUDY"/inkling_warp_v10/{intake,appeal,release}.f32 .
mv observed.json reference_projection.json
mv side.json reference_side.json
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
bash run_file.sh
python3 -B - <<'PY'
import json
def data(f):return json.load(open(f))['rows']
assert data('observed.json')==data('reference_projection.json')
PY
# Peak RSS is host-dependent. The sidecar lock includes the archived RSS field.
mv observed.json rerun.json
cp reference_projection.json observed.json
bash run_side.sh
python3 -B - <<'PY'
import json
def data(f):return json.load(open(f))['rows']
assert data('side.json')==data('reference_side.json')
PY
mv side.json rerun_side.json
cp reference_side.json side.json
sha256sum -c SIDE_CHECK.sha256
python3 -B verify_matrices.py >matrix_replay.json
python3 -B side_check.py >side_replay.json
python3 -B - "$n" <<'PY'
import json,sys,pathlib
for name in ('matrix_replay.json','side_replay.json'):
    old=json.loads((pathlib.Path(sys.argv[1])/name).read_text())
    new=json.load(open(name))
    for left,right in zip(old,new,strict=True):
        if 'relative_error' in left:
            assert abs(left.pop('relative_error')-right.pop('relative_error'))<1e-10
        assert left==right
PY
```

The Python verifier separately reconstructs each installed hash using integer significands and exact source conversions. The second implementation of collision coding counts neighbors of each **known original** and enumerates the alphabet on every ambiguous coordinate. The C code starts with the **merged value** on undo. The two checks agree on every matrix's ordinary merged bytes, stream hash, number of saved bits and nearest-source error count. No model weights are in the repository.
