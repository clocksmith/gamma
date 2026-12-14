#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md notes.txt make.py data.json geometry.json certify.py layout.json permit.py count.py test_permit.py stage.sh start.sh lock.sh
(cd ../binding;shasum -a 256 role.py screen.py)
(cd ..;shasum -a 256 prepare.sh upstream.sha256 score.py lexical.py)
