#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md lock.sh start.sh stage.sh packed_gqa.c engine_gqa.py test_engine.py measure_gqa.py verify_gqa.py arm-check.json
shasum -a 256 ../siblings/{gqa_pair.c,group_ops.py} ../packed_cpu/{vector.c,checked.py} ../lifts/{pair.c,program12.py,cycle.inc} ../response/{handoff.py,domain.json} | sed 's@  ../[^/]*/@  @'
