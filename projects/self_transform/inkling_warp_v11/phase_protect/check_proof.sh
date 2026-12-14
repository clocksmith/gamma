#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c PROOF.sha256
nice -n 10 python3 -B check_orbits.py |cmp - orbits.json
