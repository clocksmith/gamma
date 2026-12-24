#!/bin/bash
# ROUND2.md's round on the CPU. Stock's new arms and the LoRA take turns. `few` and `stock` are round 1's answers, if the LoRA repeats its own.
# usage: run2.sh [ARM...], by default the four new arms. MODEL is the checkpoint folder.
test $# -gt 0 || set -- told best both fast
exec bash "$(dirname "$0")/quick.sh" sql2 --level none --more arms2.json --arms "$@" lora --window 3200 --answer 1024 --share $'\n\nQuestion: '
