#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md vector.c checked.py test_packed.py bench12.py analyze12.py start.sh lock.sh
shasum -a 256 ../lifts/{program12.py,pair.c,cycle.inc}|sed 's@  ../lifts/@  @'
