#!/usr/bin/env bash
# The default is an inspection only. This script never publishes results.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
exec node "$here/factory.mjs" "$@"
