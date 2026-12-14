#!/bin/bash
set -euo pipefail
shasum -a 256 play.py incremental.py redact.py read_cases.py selected.json judgekeys.json audit_turns.py check_cache.py test_turns.py
shasum -a 256 PLAN.md DETAILS.md stage.sh start.sh lock.sh |sed 's@  @  turns/@'
(cd ../../inkling_warp_v11/antiloop_generation;shasum -a 256 generation.py)
printf '%s  QUALIFY.sha256\n' "$(shasum -a 256 ../teachers/LOCK.sha256|cut -d' ' -f1)"
echo '53a9035f3255945704b5857657cfb00c1165090c0641c4f782a0cbf268cc16dc  public/template.txt'
echo '14028dde6657b4fbb74f639d0242e3f0b9693d00833da3b71feff0dda6515d44  public/antiloop.txt'
