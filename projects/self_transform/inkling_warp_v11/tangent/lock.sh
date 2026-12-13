#!/bin/bash
set -euo pipefail
shasum -a 256 finite.py effects.py probe.py adjudicate.py minor_check.py test_tangent.py smoke_tangent.py inputs.py
shasum -a 256 PLAN.md FROZEN.sha256 stage.sh start.sh lock.sh |sed 's@  @  argument/@'
printf '%s  CS.sha256\n' "$(shasum -a 256 ../coupling/LOCK.sha256|cut -d' ' -f1)"
printf '%s  independent.json\n' "$(shasum -a 256 ../extent/independent.json|cut -d' ' -f1)"
printf '%s  fitting.json\n' "$(python3 -B inputs.py ../duel/panels.json|shasum -a 256|cut -d' ' -f1)"
