set -eu
source settings.sh quads/validation-cases.json
sha256sum -c quads/score.sha256
nice -n 10 timeout 2m python3 -B quads/train.py validate >quads/preds.json
python3 -B quads/quadjudge.py quads/validation-key.json quads/preds.json > quads/verdict.json
