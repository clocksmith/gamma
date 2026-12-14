#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md BOUND.md measure.py radial.py matrix.py judge.py test_radial.py smoke.py lock.sh
shasum -a 256 ../complex_budget/{alphabet.bin,budget_map.py,fit_budget.py,books.py,RECEIPT.sha256}
shasum -a 256 ../complex_lora/{complex_map.py,fit_real.py,train_functions.py,RECEIPT.sha256}
shasum -a 256 ../peft_live/{receipts/start.json,public_data.py,RECEIPT.sha256} ../peft_check/{compare.py,pins.json,results.json}
shasum -a 256 ../phase_response/FIT.sha256
