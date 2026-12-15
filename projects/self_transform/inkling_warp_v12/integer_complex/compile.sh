#!/bin/sh
set -eu
: "${MAP_LIB:?absolute output path}"
case "$(uname -s)" in
    Darwin) opt="-lm" ;;
    Linux) opt="-march=native -mprefer-vector-width=512 -fopenmp -lcrypto -lm" ;;
    *) exit 2 ;;
esac
case "${1:-live}" in
    test) opt="-DPHASE_TEST $opt" ;;
    scalar) opt="-DPHASE_TEST -DPHASE_SCALAR $opt" ;;
    live) ;;
    *) exit 2 ;;
esac
cc -std=c11 -O3 -Wall -Wextra -Werror -fPIC -shared -fno-fast-math -ffp-contract=off maps.c $opt -o "$MAP_LIB"
