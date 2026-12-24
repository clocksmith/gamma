#!/bin/bash
# ROUND2.md's round on the GPU. All seven arms take turns in one process, and nothing of round 1 is used.
# usage: run2-gpu.sh LANES, the number that the plan names. MODEL is the checkpoint folder.
# quick.sh starts it, checks every pin and watches the memory. This only makes sure that the pins name what the GPU and this round add.
cd "$(dirname "$0")" || exit 1
lanes=${1:?the number of lanes that the plan names}
for f in quick.py quick.sh shared.py device.py device_check.py saved.pt arms2.json told.jsonl both.jsonl run2-gpu.sh; do
    grep -q "  $f\$" PINS.sha256 || { echo "$f is not pinned"; exit 1; }
done
export DEVICE=cuda
exec bash quick.sh sql2-gpu --level none --more arms2.json --arms stock few told best both fast lora --lanes "$lanes" --gigabytes 34 --window 3200 --answer 1024 --share $'\n\nQuestion: '
