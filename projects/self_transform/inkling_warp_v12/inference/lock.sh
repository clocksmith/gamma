#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md start.sh lock.sh stage.sh checks.json full.json session-check.json |sed 's@  @  inference/@'
shasum -a 256 increment.c merge12.py live_menu.py test_merge.py dry_resident.py run_resident.py judge_resident.py
shasum -a 256 ../gqa_cpu/{engine_gqa.py,packed_gqa.c,test_engine.py} ../packed_cpu/{vector.c,checked.py} ../punctuation/images.json ../generation/audit_functions.py|sed 's@  ../[^/]*/@  @'
shasum -a 256 ../generation/functions-run/{*.bin,*.json} |sed 's@  ../generation/@  @'
printf '%s  GENERATION.sha256\n' "$(shasum -a 256 ../generation/LOCK.sha256|cut -d' ' -f1)"
