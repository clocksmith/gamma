#!/bin/bash
set -euo pipefail
bash seal.sh
shasum -a 256 blind.sha256
git add --sparse blind.* deployment.md export.py fresh/{score,test_score}.py gen.py lift.bin lift.sha seal.py seal.sh freeze-blind.sh dev.jsonl
git diff --cached --check
git commit -m "Seal one lifting program, held-out range prompts and independent scorer" -m 'Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>'
