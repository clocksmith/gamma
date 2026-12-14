#!/bin/sh
set -eu
case "$1" in
    test) src=test_entry.c ;;
    live) src=bridge.c ;;
    *) exit 2 ;;
esac
: "${GRID_LIB:?absolute path to output library}"
case "$(uname -s)" in
    Darwin) set -- -lm ;;
    Linux) set -- -march=native -mprefer-vector-width=512 -fopenmp -lcrypto -lm ;;
    *) exit 2 ;;
esac
cc -std=c11 -O3 -Wall -Wextra -Werror -fPIC -shared -fno-fast-math -ffp-contract=off "$src" "$@" -o "$GRID_LIB"
