#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 SYNTHETIC.sha256 synthetic.json learned/*.bin learned/*.json \
  pt_fit.py pt_packet.py pt_public.py pt_grade.py test_packet.py public_lock.sh \
  ../complex_budget/{fit_budget.py,budget_map.py,books.py,matrix.py,alphabet.bin,RECEIPT.sha256} \
  ../complex_lora/{fit_real.py,complex_map.py,train_functions.py} \
  ../peft_live/{public_data.py,SPECTRA.sha256} ../peft_check/{pins.json,results.json,compare.py}
