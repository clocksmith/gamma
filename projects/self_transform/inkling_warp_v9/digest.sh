#!/bin/bash
set -euo pipefail
git ls-files --cached --others --exclude-standard . |grep -v '^RECEIPT.sha256$' |LC_ALL=C sort -u|xargs shasum -a 256 > RECEIPT.sha256
