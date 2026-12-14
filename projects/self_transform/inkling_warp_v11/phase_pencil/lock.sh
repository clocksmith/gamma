#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md exact.py second.py planes.py measure_pen.py test_pen.py grade_pen.py lock.sh run.sh
shasum -a 256 ../phase_path/{RECEIPT.sha256,measured/{11,17,23}/0[1-9].json} \
  ../complex_lora/{complex_map.py,fit_real.py,train_functions.py} ../complex_budget/matrix.py \
  ../peft_live/{public_data.py,spectra/0[1-9].json} ../peft_check/{pins.json,results.json,compare.py}
