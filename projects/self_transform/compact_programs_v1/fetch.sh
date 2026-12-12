#!/bin/sh
set -eu
mkdir -p corpus
fetch_lang() {
  for split in train dev test; do
    url="https://raw.githubusercontent.com/UniversalDependencies/UD_$1/r2.15/$2-ud-$split.conllu"
    path="corpus/${2%_*}-$split"
    if [ ! -f "$path" ]; then
        curl -fSLs --retry 2 --max-time 50 "$url" -o "$path.partial"
        mv "$path.partial" "$path"
    fi
  done
}
fetch_lang English-EWT en_ewt
fetch_lang German-GSD de_gsd
fetch_lang Spanish-AnCora es_ancora
