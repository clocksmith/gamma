#!/bin/bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
if test -e ../phase_shell/carrier.c;then
   source_dir=../phase_shell
   export PYTHONPATH=.:../phase_shell:../fold:../bithead:../route
else
   source_dir=.
   export PYTHONPATH=.
fi
work_native=$(mktemp -d)
export ORBIT_LIB="$work_native/combo.so"
cleanup_orbit() {
   if test -f "$ORBIT_LIB"; then unlink "$ORBIT_LIB";fi
   rmdir "$work_native"
}
trap cleanup_orbit EXIT
cc -std=c11 -O3 -Wall -Wextra -Werror -fPIC -shared "$source_dir/carrier.c" native.c -o "$ORBIT_LIB"
