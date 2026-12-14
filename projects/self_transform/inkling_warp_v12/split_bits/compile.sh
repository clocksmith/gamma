#!/bin/bash
# Input files are fixed by LOCK.sha256. Script works in the study and flat run folders.
set -euo pipefail
d=$(cd "$1" && pwd)
cd "$(dirname "$0")"
if test -d src;then scalar=src;writer=src;boundary=src;operators=src
else scalar=../range;writer=../residues;boundary=../stress;operators=../lifts;fi
{
    cat split.c
    sed -n '/^static inline int combine/,$p' "$writer"/residue.c
    sed -n '/^int probe(/,$p' "$boundary"/bridge.c
} > "$d"/total.c
for s in 23 16 9;do
    cc -O3 -std=c11 -Wall -Wextra -Werror -fPIC -shared -fsanitize=undefined \
      -fsanitize-undefined-trap-on-error -I"$scalar" -I"$operators" -DS="$s" \
      "$d"/total.c -o "$d"/s"$s".so
done
{
    cat "$scalar"/range.c
    sed -n '/^static inline int combine/,$p' "$writer"/residue.c
} > "$d"/more.c
for b in 3 7;do
    cc -O3 -std=c11 -Wall -Wextra -Werror -fPIC -shared -fsanitize=undefined \
      -fsanitize-undefined-trap-on-error -I"$operators" -DBITS="$b" "$d"/more.c -o "$d"/b"$b".so
done
