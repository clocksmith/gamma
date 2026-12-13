#!/bin/bash
set -euo pipefail
shasum -a 256 -c RECEIPT.sha256
for spec in profile dev blind decision smoke; do
  grep -vE '  (node_modules|chat-models)' "$spec.sha256" | shasum -a 256 -c - >/dev/null
done
for source in profile.mjs dev.mjs blind.mjs decision.mjs; do node --check "$source";done
python3 -B compile.py
node fit.mjs | cmp - packets.json
python3 -B export.py fresh/blind1.jsonl | cmp - fresh/predictions.jsonl
python3 -B fresh/score.py fresh/cases.json fresh/predictions.jsonl | cmp - fresh/score.json
(cd fresh && python3 -B -m unittest -q test_score)
python3 -B audit.py | cmp - summary.json
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cp fresh/generate.py "$tmp"
python3 -B "$tmp/generate.py" >/dev/null
cmp "$tmp/cases.json" fresh/cases.json
cmp "$tmp/prompts.jsonl" blind-input.jsonl
python3 -B -m unittest -q test_audit
python3 -B decision_audit.py decision-run*.jsonl | cmp - decision-summary.json
