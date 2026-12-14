#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md setup.sh code.c codec.py experiment.py test_codec.py score.py lock.sh
shasum -a 256 ../peft_live/public_data.py ../peft_check/{compare.py,pins.json,results.json}
shasum -a 256 ../native_library/{LOCK.sha256,measured/input.json} ../phase_capacity/LOCK.sha256
