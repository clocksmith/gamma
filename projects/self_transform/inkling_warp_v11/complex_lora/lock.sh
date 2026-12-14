#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md complex_map.py train_functions.py fit_real.py matrix.py compare_cx.py test_complex.py
shasum -a 256 ../peft_live/public_data.py ../peft_live/SPECTRA.sha256 ../peft_check/{compare.py,pins.json,results.json}
