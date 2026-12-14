#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md start.sh stage.sh lock.sh |sed 's@  @  generation/@'
shasum -a 256 functions.json functions_data.py stream12.py target_loss.py grade_functions.py learn_seq.py run_functions.py test_seq.py
shasum -a 256 ../siblings/{compact.py,group_fit.py,group_ops.py,gqa_pair.c} ../lifts/gqa.py ../languages/{assess.py,translate.py,semantics.py,judge_languages.py} |sed 's@  ../[^/]*/@  @'
printf '%s  LANGUAGE.sha256\n' "$(shasum -a 256 ../languages/LOCK.sha256|cut -d' ' -f1)"
