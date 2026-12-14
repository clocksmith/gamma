#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md DECISION.md alphabet.bin books.py budget_map.py fit_budget.py matrix.py report_budget.py run_budget.py test_budget.py lock.sh
shasum -a 256 ../complex_lora/{complex_map.py,fit_real.py,train_functions.py,RECEIPT.sha256} ../peft_live/{public_data.py,SPECTRA.sha256} ../peft_check/{pins.json,results.json,compare.py}
