#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=../primary:../query:../coupling:../signed:../duel:.. PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c INTERIM.sha256
shasum -a 256 -c FROZEN.sha256
shasum -a 256 -c APP.sha256
python3 -B -m unittest test_interim
if [[ -d primary ]];then
    python3 -B interim.py verify
    if [[ -e recount.json ]];then python3 -B interim.py compare;fi
    if [[ ${WITH_BROWSER:-0} == 1 ]];then
        (cd primary && python3 -B ../visual_check.py)
    fi
fi
