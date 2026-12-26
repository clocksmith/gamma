#!/bin/bash
# PLAN.md's run on Jupiter's processor. usage: run.sh STEP, from a folder made of round 2's pinned runner and ASK.sha256's files for that step. MODEL is the checkpoint folder.
exec bash "$(dirname "$0")/quick.sh" "cost-$1" --level none --more arms.json --arms fast one fixed lora --window 3200 --answer 1024 --share $'\n\nQuestion: '
