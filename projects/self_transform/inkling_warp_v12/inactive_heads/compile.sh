#!/bin/sh
set -eu
: "${MASK_LIB:?absolute output path}"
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
cc -std=c11 -O3 -Wall -Wextra -Werror -fPIC -shared -fno-fast-math -ffp-contract=off heads.c $opt -o "$MASK_LIB"
cc -std=c11 -O3 -Wall -Wextra -Werror -fPIC -shared -fno-fast-math -ffp-contract=off profile.c $opt -o "$MASK_LIB.profile"
: "${HYBRID_DOT:?product destination}"
cc -std=c11 -O3 -Wall -Wextra -Werror -fPIC -shared -fno-fast-math -ffp-contract=off heads_dot.c $opt -o "$HYBRID_DOT"
