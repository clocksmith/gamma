set -eu
cd "$(dirname "$0")/.."
python3 quads/quadjudge.py quads/validation-key.json quads/preds.json |cmp - quads/verdict.json
python3 quads/check.py |cmp - quads/changes.json
python3 quads/report.py |cmp - quads/README.md
