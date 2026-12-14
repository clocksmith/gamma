#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md CAPACITY.md FORMAT.md color.py color.json setup.sh lock.sh three.c coords.py bank.py transition.py test_three.py run_three.py grade_three.py
shasum -a 256 ../native_gauge/{project.py,axes.py,RECEIPT.sha256,measured/projections.json}
shasum -a 256 ../native_phase/{native.py,choices.py,cells.c} ../native/promoted.h
shasum -a 256 ../peft_live/public_data.py ../peft_check/{compare.py,pins.json,results.json}
python3 -B color.py |cmp - color.json
