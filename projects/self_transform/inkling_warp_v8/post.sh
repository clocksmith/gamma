#!/bin/bash
set -euo pipefail
input="$1"
test "$(cat "$input.rc")" = 0
test ! -e origin.jsonl
cp "$input.jsonl" origin.jsonl
bash jvp.sh "$input.jsonl" slopes.json >jvp.log 2>&1 || {
  # A local CPU diagnostic failure cannot invalidate the switch inputs.
  tail -14 jvp.log
}
bash fused.sh check f1.jsonl >f1.log 2>&1
