set -eu
source settings.sh quads/train-cases.json
sha256sum -c quads/score.sha256
nice -n 10 timeout 8m python3 -B quads/train.py train > quads/fit.json
