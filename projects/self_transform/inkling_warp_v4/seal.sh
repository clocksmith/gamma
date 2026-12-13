set -eu
python3 -B seal.py
bash freeze.sh blind SEAL.md compact.mjs compact.wgsl gpu.mjs lift.bin lift.sha export.py >blind.sha256
echo '14f7686957c061b343cb9f4c2e36d5098355f83a5decbe7c0af49cf6123ba978  blind-input.jsonl' >>blind.sha256
