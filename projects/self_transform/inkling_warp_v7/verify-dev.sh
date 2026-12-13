#!/bin/bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
python3 cases.py | cmp - cases.json
python3 conflict.py | cmp - conflict.json
python3 deadline.py | cmp - deadline.json
python3 gate.py b2.jsonl cases.json | cmp - return.txt
python3 gate.py c1.jsonl conflict.json | cmp - conflict.txt
node sanity.mjs
if [[ -n ${DOPPLER_ROOT:-} ]]; then
  node tiny.mjs "$DOPPLER_ROOT" | cmp - tiny.json
fi
