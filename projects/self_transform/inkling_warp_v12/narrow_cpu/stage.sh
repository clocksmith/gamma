#!/usr/bin/env bash
# stage.sh DEST starts from this archive and never touches other studies.
set -euo pipefail
cd "$(dirname "$0")"
out=${1:?provide an empty directory}
mkdir -p "$out/narrow_cpu"
out=$(cd "$out/narrow_cpu" && pwd)
test ! -e "$out/LOCK.sha256"
bash lock.sh|cmp - LOCK.sha256
while read -r sha k;do
    mkdir -p "$out/$(dirname "$k")"
    cp "$k" "$out/$k"
done <LOCK.sha256
cp LOCK.sha256 "$out/"
cd "$out"
shasum -c LOCK.sha256 >/dev/null
