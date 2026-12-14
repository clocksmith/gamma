#!/bin/sh
set -eu
case "$(uname -s)" in
    Darwin) set -- -lm ;;
    Linux) set -- -march=native -mprefer-vector-width=512 -fopenmp -lm ;;
    *) exit 2 ;;
esac
cc -O3 -std=c11 -fPIC -shared -ffp-contract=off -fno-fast-math -Wall -Wextra -Werror read_grid.c "$@" -o "$DOT_GRID"
