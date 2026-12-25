#!/bin/bash
# study B4; run from this folder. bash run_b4.sh OUT.jsonl N HIGH HOLD|rule SEED...
out=$1 n=$2 high=$3 hold=$4; shift 4; [ "$hold" = rule ] && hold=
for s in "$@"; do python3 b4.py $n $high $s $hold >> $out || echo "FAILED $n $high $s" >> $out.failed; done
