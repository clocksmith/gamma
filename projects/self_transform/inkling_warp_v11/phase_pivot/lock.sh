#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md lock.sh setup.sh solver.py test_pivot.py provider.py measure_pivot.py witness.py audit_pivot.py full_fixture.py
shasum -a 256 ../phase_path/{SYNTHETIC.sha256,PUBLIC.sha256}
(cd ../phase_path;bash synthetic_lock.sh | cmp - SYNTHETIC.sha256;bash public_lock.sh | cmp - PUBLIC.sha256)
shasum -a 256 ../radius/{matrix.py,measured/{8,14,20}/0{3,4,5,8}.json} ../native_gauge/measured/projections.json
shasum -a 256 ../peft_live/{receipts/start.json,spectra/0[1-9].json}
