#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md PROOF.md cells.c choices.py native.py audit.py run_native.py grade.py test_native.py setup.sh lock.sh
shasum -a 256 ../native/{promoted.h,RECEIPT.sha256} ../radius/{RECEIPT.sha256,matrix.py}
shasum -a 256 ../duel/runs/solo-S{2,4}/{locked.json,plain_lora.f32,svd_lora.f32}
shasum -a 256 ../complex_lora/{fit_real.py,train_functions.py,complex_map.py}
shasum -a 256 ../peft_live/{public_data.py,RECEIPT.sha256} ../peft_check/{compare.py,pins.json,results.json}
