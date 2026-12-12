#!/bin/sh
set -eu
tmp=$(mktemp -d)
trap 'rm -f "$tmp/forward.so"; rmdir "$tmp"' EXIT
c++ -std=c++17 -O3 -ffp-contract=fast -fPIC -shared -Wall -Wextra -Werror forward.cc -o "$tmp/forward.so"
if [ "$1" = check ]; then
  python3 -B test_forward.py "$tmp/forward.so"
else
  shasum -a 256 -c FREEZE.sha256
  python3 -B experiment.py "$1" "$2" "$tmp/forward.so"
fi
