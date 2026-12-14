#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md setup.sh provider.py fourth.py qualify.py check.py lock.sh
shasum -a 256 ../peft_check/{compare.py,pins.json,results.json}
shasum -a 256 ../peft_live/{public_data.py,receipts/{start,item-09}.json}
shasum -a 256 ../native_gauge/{project.py,measured/projections.json}
shasum -a 256 ../factor_entropy/{experiment.py,code.c,codec.py,measured/{1,2,6}.json}
