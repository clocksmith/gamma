#!/usr/bin/env bash
# Offline, CPU-only checks of published development evidence. No private model or reserve.
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 > /dev/null
bash -n service.sh
python3 -B smoke.py
python3 -B trees.py
python3 -B - <<'PY'
import contextlib, io, tempfile
from pathlib import Path
from tasks import build
with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as log:
    build(Path(tmp)/'data')
if log.getvalue() != Path('TASKS.sha256').read_text():
    raise ValueError('development task regeneration failed')
PY
python3 -B report.py | cmp - TABLES.md
echo "Verified ST14 receipts, function trees, packet bytes and reconstructed tables."
