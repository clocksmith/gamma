#!/bin/bash
# PLAN.md's round. Questions on one database share its tables, which quick.py reads once for each arm.
exec bash "$(dirname "$0")/quick.sh" sql --level none --arms stock few lora --window 3200 --answer 1024 --share $'\n\nQuestion: '
