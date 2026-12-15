#!/usr/bin/env bash
# Use the frozen worker verbatim in a fresh staging directory.
set -euo pipefail
cd "$(dirname "$0")"
test ! -e product.so
shasum -a 256 -c LOCK.sha256 > /dev/null
# FileFinder otherwise selects the ctypes library as a Python extension.
if [[ ! -e product ]]; then
    mkdir product
    ln -s ../product.py product/__init__.py
fi
test product.py -ef product/__init__.py
check_module() {
    python3 -B - <<'PY'
from pathlib import Path
import product
assert Path('product.py').samefile(product.__file__), 'wrong product import'
PY
}
check_module
bash products.sh
check_module
