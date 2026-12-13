#!/bin/bash
set -euo pipefail
shasum -a 256 PANEL.sha256 METHOD.md stage.sh start.sh lock.sh
shasum -a 256 bitcode.py learn.py choose.py controls.py bench.py layout_head.py extract.py switches.py
shasum -a 256 route_score.py test_routes.py test_bitcode.py smoke_head.py smoke_choose.py audit_head.py
shasum -a 256 layout.json retain.json
(cd ..;shasum -a 256 prepare.sh upstream.sha256)
