#!/bin/bash
set -eu
task="$1"
result="$2"
test "$(python3 gate.py "$result" "$task" | tail -1)" = 'qualifies True'
python3 extract.py "$task" "$result" >fit.json
bash build.sh
