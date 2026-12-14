#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md MATH.md CERTIFICATE.md setup.sh sphere.c certificate.c field.py grade_sphere.py trial_sphere.py test_sphere.py lock.sh
shasum -a 256 ../complex_lora/{matrix.py,fit_real.py,complex_map.py,train_functions.py,RECEIPT.sha256}
shasum -a 256 ../peft_live/public_data.py ../peft_check/{compare.py,pins.json,results.json}
