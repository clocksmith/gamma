#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md RELAX* relax.cpp check_relax.py relax.txt setup.sh lock.sh codes.py decoder.json blocks.c cells.py library.py change.py test_bank.py run_bank.py grade_bank.py
shasum -a 256 ../native_gauge/{project.py,axes.py,RECEIPT.sha256,measured/projections.json}
shasum -a 256 ../native_phase/{native.py,choices.py,cells.c} ../native/promoted.h
shasum -a 256 ../peft_live/public_data.py ../peft_check/{compare.py,pins.json,results.json}
shasum -a 256 ../native_library/{three.c,coords.py,bank.py,color.py,RECEIPT.sha256,measured/input.json,measured/3-*.json}
shasum -a 256 ../phase_rate/{alphabets.py,audit.json,RECEIPT.sha256}
shasum -a 256 ../factor_entropy/{codec.py,code.c,experiment.py,RECEIPT.sha256,measured/{1,2,6}.json}
