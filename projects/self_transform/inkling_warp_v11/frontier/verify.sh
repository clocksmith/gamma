#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=../duel PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c LOCK.sha256
(cd ../duel;shasum -a 256 -c RECEIPT.sha256)
python3 -m unittest test_capacity test_frontier_checker
python3 capacity.py ../duel/manifest.json ../duel/results.jsonl |cmp - bounds.json
python3 verify_frontier.py ../duel/manifest.json ../duel/results.jsonl bounds.json |cmp - verified.json
python3 tabulate_frontier.py |cmp - TABLES.md
