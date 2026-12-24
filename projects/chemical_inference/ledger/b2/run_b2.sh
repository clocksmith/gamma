#!/bin/bash
# study B2, seeds 1 to 20, every cell; run from this folder
rm -f b2.jsonl
for n in 20 30 50 80; do for q in 3.5 4.26; do python3 sat.py $n $q $(seq 1 20) >> b2.jsonl || exit 1; done; done
