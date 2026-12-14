#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md FIT.md start.sh stage.sh lock.sh|sed 's@  @  workflows/@'
shasum -a 256 policies.json symbolic.json check_policy.py policy_data.py policy_rules.py scenes.py run_policy.py grade_policy.py test_policy.py
printf '%s  GENERATION.sha256\n' "$(shasum -a 256 ../generation/LOCK.sha256 |cut -d' ' -f1)"
printf '%s  languages-run/exit.json\n' "$(shasum -a 256 ../languages/languages-run/exit.json|cut -d' ' -f1)"
