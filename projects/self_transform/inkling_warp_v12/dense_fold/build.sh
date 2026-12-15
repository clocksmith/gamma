#!/usr/bin/env bash
set -euo pipefail
: "${GRID_LIB:?absolute output path}"
case "$(uname -s)" in
    Darwin) opts=(-lm) ;;
    Linux) opts=(-march=native -mprefer-vector-width=512 -fopenmp -lcrypto -lm) ;;
    *) exit 2 ;;
esac
common=(-std=c11 -O3 -Wall -Wextra -Werror -fPIC -fno-fast-math -ffp-contract=off)
cc "${common[@]}" -shared fold.c "${opts[@]}" -o "$GRID_LIB"
cc "${common[@]}" -shared read_fold.c "${opts[@]}" -o "$GRID_LIB.dot"
if [[ ${1:-} == test ]];then
    cc "${common[@]}" boundary.c "${opts[@]}" -o "$GRID_LIB.check"
    "$GRID_LIB.check"
fi
