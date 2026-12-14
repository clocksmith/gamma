#!/bin/bash
set -euo pipefail
shasum -a 256 loop_inputs.py loop_judge.py loop_live.py loop_program.py test_loop.py test_grid.py
shasum -a 256 base.json transcripts.json worlds.json input.json prior.json
shasum -a 256 PLAN.md lock.sh stage.sh start.sh |sed 's@  @  paired/@'
(cd ../complex_lora;shasum -a 256 complex_map.py train_functions.py fit_real.py)
(cd ../complex_budget;shasum -a 256 budget_map.py fit_budget.py books.py alphabet.bin)
(cd ../radius;shasum -a 256 matrix.py measure.py radial.py)
printf '%s  PUBLIC.sha256\n' "$(shasum -a 256 ../peft_live/LOCK.sha256|cut -d' ' -f1)"
