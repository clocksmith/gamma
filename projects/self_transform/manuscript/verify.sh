#!/bin/bash
set -euo pipefail
shasum -a 256 -c SNAPSHOT.sha256
(cd ../inkling_warp_v3 && bash verify.sh)
(cd ../inkling_warp_v4 && bash verify.sh)
(cd ../inkling_warp_v5 && bash verify.sh)
(cd ../inkling_warp_v6 && bash verify.sh)
(cd ../inkling_warp_v7 && bash verify.sh)
(cd ../inkling_warp_v8 && bash verify.sh)
(cd ../inkling_warp_v9 && bash verify.sh)
(cd ../inkling_warp_v10 && bash verify.sh)
(cd ../inkling_warp_v11 && bash verify.sh)
(cd ../inkling_warp_v11/ceilings && bash verify.sh)
(cd ../inkling_warp_v11/binding && bash verify.sh)
(cd ../inkling_warp_v11/extent && bash verify.sh)
(cd ../inkling_warp_v11/fold && bash verify.sh)
(cd ../inkling_warp_v11/bithead && bash verify.sh)
(cd ../inkling_warp_v11/route && bash verify.sh)
(cd ../inkling_warp_v11/domains && bash verify.sh)
(cd ../inkling_warp_v11/decision_rank && bash verify.sh)
(cd ../inkling_warp_v11/finite_rank && bash verify.sh)
(cd ../inkling_warp_v11/lanes && bash verify.sh)
(cd ../inkling_warp_v11/native && bash verify.sh)
(cd ../inkling_warp_v11/revisit && bash verify.sh)
(cd ../inkling_warp_v11/attribution && bash verify.sh)
(cd ../inkling_warp_v11/peft_check && bash verify.sh)
(cd ../inkling_warp_v11/peft_live && bash verify.sh)
(cd ../inkling_warp_v11/complex_lora && bash verify.sh)
(cd ../inkling_warp_v11/complex_budget && bash verify.sh)
(cd ../inkling_warp_v11/complex_turn && bash verify.sh)
(cd ../inkling_warp_v11/query17 && bash verify.sh)
(cd ../inkling_warp_v11/split17 && bash verify.sh)
(cd ../inkling_warp_v11/phase_response && bash verify.sh)
(cd ../inkling_warp_v11/response_rank && bash verify.sh)
(cd ../inkling_warp_v11/radius && bash verify.sh)
(cd ../inkling_warp_v11/phase_exact && bash verify.sh)
(cd ../inkling_warp_v11/phase_path && bash verify.sh)
(cd ../inkling_warp_v11/phase_plane && bash verify.sh)
(cd ../inkling_warp_v11/native_phase && bash verify.sh)
(cd ../inkling_warp_v11/native_energy && bash verify.sh)
(cd ../inkling_warp_v11/native_gauge && bash verify.sh)
(cd ../inkling_warp_v11/native_joint && bash verify.sh)
(cd ../inkling_warp_v11/duel && bash verify.sh)
(cd ../inkling_warp_v11/frontier && bash verify.sh)
(cd ../inkling_warp_v11/resident && bash verify.sh)
(cd ../inkling_warp_v11/native_library && bash verify.sh)
(cd ../inkling_warp_v11/phase_capacity && bash verify.sh)
(cd ../inkling_warp_v11/factor_entropy && bash verify.sh)
(cd ../inkling_warp_v11/phase_sphere && bash verify.sh)
(cd ../inkling_warp_v11/phase_rate && bash verify.sh)
(cd ../inkling_warp_v11/phase_nonlinear && bash verify.sh)
(cd ../inkling_warp_v11/phase_bank && shasum -a 256 -c RELAX.sha256)
bash render.sh
shasum -a 256 -c SNAPSHOT.sha256
pdftotext -layout working.pdf - | cmp - build/main.txt
if grep -Eq 'Overfull|undefined references|Missing character' build/main.log; then exit 1; fi
python3 - <<'PY'
from pathlib import Path
pages = Path('build/main.txt').read_text().split('\f')
counts=[len([line for line in page.splitlines() if line.strip()]) for page in pages if page.strip()]
assert len(counts)==53 and min(counts)>30
print('Rendered lines per page',counts)
PY
