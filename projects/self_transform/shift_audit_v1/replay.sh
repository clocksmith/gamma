#!/bin/sh
# Run in a fresh copy of the experiment directory. Never overwrite a receipt.
set -eu
cd "$(dirname "$0")"
case "${1-}" in
 check)
    (cd audit && ../single test_bounds.py && ../single verify.py first)
    (cd audit/ref && ../../single -m unittest)
    (cd window && ../single controls.py && ../single verify.py first)
    (cd window/ref && ../../single -m unittest)
    (cd judge && ../single -m unittest)
    ;;
 ratings)
    test ! -e dev.tsv
    test ! -e dev/study1.py
    gzip -dc dev/study1.py.gz > dev/study1.py
    unzip -p ml-100k.zip ml-100k/u.data | awk '$1<=300' > dev.tsv
    ./single holdout/freeze.py
    shasum -a 256 -c FREEZE.sha256
    ./single check.py
    ./single confirm.py results/predictions
    ./single judge/score.py holdout/events.json results/predictions.json results/replay.json
    cmp results/score.json results/replay.json
    shasum -a 256 -c results/outputs.sha256
    ;;
 rolling)
    cd window
    shasum -a 256 -c FREEZE.sha256
    ../single blind/cases.py
    ../single run.py "${2:?new result directory required}"
    status=0
    ../single ref/judge.py "$2/results.json" "$2/verdict.json" || status=$?
    ../single verify.py "$2"
    exit "$status"
    ;;
 timing)
    cd audit
    shasum -a 256 -c FREEZE.sha256
    ../single blind/cases.py
    ../single runner.py "${2:?new result directory required}"
    status=0
    ../single ref/judge.py "$2/results.json" "$2/verdict.json" || status=$?
    ../single verify.py "$2"
    exit "$status"
    ;;
 *) echo "Usage: $0 check | ratings | timing NEW_DIRECTORY | rolling NEW_DIRECTORY" >&2; exit 2;;
esac
