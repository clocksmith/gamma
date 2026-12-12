#!/bin/sh
set -eu
cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
shasum -a 256 -c RECEIPT.sha256
cp -R single engine.c compile.sh engine.py wire.py development.npz.gz verify.py judge fitted scores MECHANISM.sha256 "$work/"
if [ "${1-}" = '--full' ]; then
    cp -R corpus.py search.py blocks.py SOURCES.sha256 "$work/"
    mkdir "$work/blind"
    cp blind/seed.bin blind/generate.py "$work/blind/"
    cp blind/SHA256SUMS "$work/original-cases"
    cp -R corpus "$work/"
fi
cd "$work"
./compile.sh
./single verify.py
(cd judge && ../single -m unittest)
if [ "${1-}" = '--full' ]; then
    shasum -a 256 -c SOURCES.sha256
    ./single corpus.py
    gzip -dc development.npz.gz | cmp - development.npz
    ./single blind/generate.py
    cmp original-cases blind/SHA256SUMS
    ./single engine.py
    ./single search.py new
    for f in policies.json de_fixed.rev es_fixed.rev de_program.rev es_program.rev de_adapter.i16 es_adapter.i16; do
       cmp "new/$f" "fitted/$f"
    done
    ./single judge/score.py blind/cases.json new/policies.json new/verdict.json
    cmp scores/verdict.json new/verdict.json
    gzip -dc scores/transitions.json.gz | cmp - new/transitions.json
    echo 'Reproduced programs, policies, transitions and verdict. Timings vary.'
fi
