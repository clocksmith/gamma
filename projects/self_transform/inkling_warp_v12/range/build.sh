#!/bin/bash
# $1 names the caller's temporary output directory
set -euo pipefail
out=$1
test -d "$out"
{
    cat range.c
    sed -n '/^static inline int combine/,$p' ../residues/residue.c
    sed -n '/^int probe(/,$p' ../stress/bridge.c
} >"$out/impl.c"
for b in 1 3 7;do
    cc -O3 -fPIC -shared -Wall -Wextra -Werror -I../lifts -std=c11 \
       -fsanitize=undefined -fsanitize-undefined-trap-on-error -DBITS="$b" \
       "$out/impl.c" -o "$out/p$b.so"
done
