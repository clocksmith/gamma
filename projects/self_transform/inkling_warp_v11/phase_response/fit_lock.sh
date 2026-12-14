#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md ACQUISITION.md CAPTURE.sha256 capture.py identity.json identity.py check_capture.py
shasum -a 256 functions.py responses.py response_map.py matrix.py run_response.py score_response.py test_response.py fit_lock.sh
shasum -a 256 ../complex_budget/{fit_budget.py,budget_map.py,alphabet.bin,books.py,RECEIPT.sha256} ../complex_lora/{complex_map.py,fit_real.py,train_functions.py,RECEIPT.sha256} ../peft_live/{public_data.py,SPECTRA.sha256,receipts/start.json} ../peft_check/{pins.json,results.json,compare.py}
