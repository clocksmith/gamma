#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md INVENTORY.md stage.sh start.sh lock.sh | sed 's@  @  languages/@'
shasum -a 256 lang_inputs.py play_language.py full_lora.py reader12.py check_routed.py routed.c cases_lang.json inventory.json languages.json
shasum -a 256 ../turns/{incremental,read_cases}.py | sed 's@  ../turns/@  @'
printf '%s  LOCK.sha256\n' "$(shasum -a 256 ../service/LOCK.sha256|cut -d' ' -f1)"
echo "f2a27fd21f590803e40145318170094359a2316e8dd43c99ba213c9610adf37d  yang-development.jsonl"
