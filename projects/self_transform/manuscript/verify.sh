#!/bin/bash
set -euo pipefail
shasum -a 256 -c SNAPSHOT.sha256
(cd ../inkling_warp_v3 && bash verify.sh)
(cd ../inkling_warp_v4 && bash verify.sh)
(cd ../inkling_warp_v5 && bash verify.sh)
(cd ../inkling_warp_v6 && bash verify.sh)
(cd ../inkling_warp_v7 && bash verify.sh)
(cd ../inkling_warp_v8
 # Preserve the complete original list, including the hashes of local CPython caches.
 test "$(wc -l < CACHE.sha256)" -eq 14
 test "$(grep -Ec '^[a-f0-9]{64}  __pycache__/[^/]+\.cpython-313\.pyc$' CACHE.sha256)" -eq 14
 LC_ALL=C sort -k2,2 RECEIPT.sha256 CACHE.sha256 | shasum -a 256 |
   grep -q '^b1cd4de7c4729904065f4837ba1ec71fcf057aab61f6ea7a4becb31ef06a0616  -$'
 bash verify.sh)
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
(cd ../inkling_warp_v11/phase_bank && bash verify.sh)
(cd ../inkling_warp_v11/phase_four && bash verify.sh)
(cd ../inkling_warp_v11/phase_prices && bash verify.sh)
(cd ../inkling_warp_v11/phase_shell && bash verify.sh)
(cd ../inkling_warp_v11/phase_fourth && bash verify.sh)
(cd ../inkling_warp_v11/phase_many && bash verify.sh)
(cd ../inkling_warp_v11/phase_groups && bash verify.sh)
(cd ../inkling_warp_v11/primary && bash verify.sh signed && bash verify.sh coupling && bash verify.sh query)
(cd ../inkling_warp_v11/head_to_head && bash check_interim.sh)
(cd ../inkling_warp_v11/phase_margin && bash verify.sh)
(cd ../inkling_warp_v11/loop_decision && bash verify.sh)
(cd ../inkling_warp_v11/native_live && bash verify.sh)
(cd ../inkling_warp_v11/phase_head && bash verify.sh)
(cd ../inkling_warp_v11/phase_fleet && bash verify.sh)
(cd ../inkling_warp_v11/phase_fit && bash verify.sh)
(cd ../inkling_warp_v11/phase_channel && bash verify.sh)
(cd ../inkling_warp_v11/phase_protect && bash verify.sh)
(cd ../inkling_warp_v11/phase_pivot && bash verify.sh)
(cd ../inkling_warp_v11/phase_pencil && bash verify.sh)
(cd ../inkling_warp_v11/phase_transfer && bash verify.sh)
for p in teachers turns lifts learn packed_cpu doppler service languages siblings span cells generation gqa_cpu hybrid punctuation residues example stress range carry micro precision residue_cpu workflows decisions dispatch float_merge narrow_merge recovery_cost stack_drift integer_bridge integer_complex inactive_heads; do
  (cd ../inkling_warp_v12/"$p" && bash verify.sh)
done
(cd ../inkling_warp_v12/response && bash verify_domain.sh)
(cd ../inkling_warp_v12/slot_calls && shasum -a 256 -c OUTSIDE.sha256 >/dev/null && bash verify.sh --outside)
(cd ../inkling_warp_v12/slot_calls && bash verify.sh)
(cd ../inkling_warp_v12/call_parts && shasum -a 256 -c RECEIPT.sha256 >/dev/null && bash verify.sh)
(cd ../inkling_warp_v12/call_sites && bash verify.sh)
(cd ../inkling_warp_v12/two_byte && shasum -a 256 -c CPU.sha256 >/dev/null &&
 shasum -a 256 -c LOCK.sha256 >/dev/null && bash -n qualify.sh && python3 -B check_product.py amd)
(cd ../inkling_warp_v12/integer_service && shasum -a 256 -c RECEIPT.sha256 >/dev/null && bash verify.sh)
for p in integer_complex inactive_heads; do
  (cd ../inkling_warp_v12/"$p" && shasum -a 256 -c RECEIPT.sha256 >/dev/null)
done
(cd ../inkling_warp_v12/inactive_heads && python3 -B tables_cpu.py | cmp - CPU.md)
(cd ../inkling_warp_v12/phase_service && shasum -a 256 -c RECEIPT.sha256 >/dev/null &&
 bash verify.sh && python3 -B tables.py | cmp - TABLES.md)
(cd ../inkling_warp_v12/head_service && bash reproduce.sh)
(cd ../inkling_warp_v14 && bash verify.sh)
bash render.sh
shasum -a 256 -c SNAPSHOT.sha256
pdftotext -layout working.pdf - | cmp - build/main.txt
if grep -Eq 'Overfull|undefined references|Missing character' build/main.log; then exit 1; fi
python3 - <<'PY'
from pathlib import Path
pages = Path('build/main.txt').read_text().split('\f')
counts=[len([line for line in page.splitlines() if line.strip()]) for page in pages if page.strip()]
assert len(counts)==98 and min(counts)>30
print('Rendered lines per page',counts)
PY
