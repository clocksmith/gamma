#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
bash lock.sh | cmp - LOCK.sha256
export PYTHONPATH=../workflows:../generation:../languages:../turns:../teachers:../service
d=$(mktemp -d)
trap 'for fn in policies-run policies.json policies-verdict.json retain.json trie.json;do if test -L "$d/$fn";then unlink "$d/$fn";fi;done;rmdir "$d"' EXIT
for p in ../workflows/policies-run ../workflows/policies.json ../workflows/policies-verdict.json ../../inkling_warp_v11/signed/retain.json trie.json; do ln -s "$PWD/$p" "$d/";done
python3 -B audit_decisions.py decisions-run "$d"|cmp - decision-verdict.json
python3 -B tables_decisions.py|cmp - TABLES.md
echo "Verified all 24 updates, 1,616 token observations, 56 generated answers, model hashes and gates."
