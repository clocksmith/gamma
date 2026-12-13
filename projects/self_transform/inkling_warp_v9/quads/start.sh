set -eu
cd ..
source settings.sh quads/train-cases.json
sha256sum -c quads/plan.sha256
nice -n 10 timeout 8m python3 -B screen.py quads/train-cases.json cache > quads/train.log
nice -n 10 timeout 8m python3 -B screen.py quads/validation-cases.json cache > quads/validation.log
