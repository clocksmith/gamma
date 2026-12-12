#!/bin/sh
set -eu
cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
# Reuse pinned data without writing to the source tree.
ln -s "$(pwd)/../writer_digits_matched/data" "$work/data"
for src in PROTOCOL.md single toy.py check.py blind judge FREEZE.sha256; do
    ln -s "$(pwd)/$src" "$work/$src"
done
shasum -a 256 -c OUTPUTS.sha256
(cd "$work" && shasum -a 256 -c FREEZE.sha256 && ./single check.py)
./single judge/test_score.py
./single judge/score.py results/rows.json "$work/verdict.json"
cmp "$work/verdict.json" results/verdict.json
if [ "${1-}" = "--full" ]; then
    ./single toy.py "$work/data" blind/cases.json "$work/new"
    cmp "$work/new/rows.json" results/rows.json
    ./single - results/trace.jsonl "$work/new/trace.jsonl" <<'PY'
import json,sys
def payload(p):
    with open(p) as f:
        for line in f:
            row=json.loads(line)
            for arm in 'BC':
                for timing in ['edit_ns','undo_with_checks_ns']:
                    del row[arm][timing]
            yield row
a,b=map(lambda p:list(payload(p)),sys.argv[1:])
assert a==b and len(a)==96
print("All scores, intermediate diagnostics and edit hashes reproduced (excluding timings).")
PY
fi
