#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md MATH.md plane.c dense.py oracle.py test_plane.py setup.sh run_plane.py pp_judge.py lock.sh
shasum -a 256 ../phase_exact/RECEIPT.sha256 ../radius/{RECEIPT.sha256,matrix.py,measure.py,radial.py}
shasum -a 256 ../complex_budget/{budget_map.py,fit_budget.py,books.py,alphabet.bin}
shasum -a 256 ../complex_lora/{complex_map.py,fit_real.py,train_functions.py,RECEIPT.sha256}
shasum -a 256 ../peft_live/{receipts/start.json,public_data.py,RECEIPT.sha256} ../peft_check/{compare.py,pins.json,results.json}
