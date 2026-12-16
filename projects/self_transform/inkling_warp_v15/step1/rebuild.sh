#!/usr/bin/env bash
# Reconstruct a disposable worker from the original source revision, without model weights.
set -euo pipefail
cd "$(dirname "$0")"
repository="$(cd "${1:?Doppler checkout}" && pwd)"
scratch="${2:?fresh directory}"
mkdir -m 700 "$scratch"
scratch="$(cd "$scratch" && pwd)"
root="$scratch/warm/doppler"
mkdir -p "$root"
git -C "$repository" archive d30bf4ae189ca256f5da8043f554337b4b9cfad6 src package.json \
  tools/bench-inkling-rollback.js reports/inkling-verification-20261206/verify-timing-0-64.jsonl | tar xf - -C "$root"
for tool in resident free warm_build warm_window warm_repair warm_entry; do
  python3 -B "../gpu/$tool.py" "$root" >/dev/null
done
mv "$scratch/warm" "$scratch/narrow"
python3 -B ../gpu/narrow_build.py "$scratch/narrow/doppler" >/dev/null
mv "$scratch/narrow" "$scratch/part"
root="$scratch/part/doppler"
python3 -B ../gpu/partition_build.py "$root" >/dev/null
(cd "$root" && shasum -a 256 -c "$OLDPWD/../gpu/PARTITION.sha256")
mkdir -p "$scratch/worker/doppler"
cp -R "$root/src" "$root/package.json" "$root"/part-*.wgsl "$scratch/worker/doppler/"
python3 -B build.py "$scratch/worker/doppler"
cd "$scratch/worker/doppler"
for code in *.mjs; do node --check "$code"; done
echo '024145a4b37c83ab270361545ce0208e81bbdb0d79b522f1d8327f0ca2e3c4d2  closure.sha256' | shasum -a 256 -c -
