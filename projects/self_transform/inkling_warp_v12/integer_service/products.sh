#!/bin/bash
cd "$(dirname "$0")" || exit 1
src=$PWD
source "$src"/../integer_bridge/env.sh
cd "$src"
export PYTHONPATH=$PWD:$PWD/../integer_bridge:$PWD/../two_byte:$PYTHONPATH
sha256sum -c --quiet DOT.sha256
test ! -f amd-products.json
test -d "$MODEL"
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
export GRID_LIB=$PWD/bridge.so DOT_GRID=$PWD/products.so
(cd ../integer_bridge && sh compile.sh live)
sh build.sh
nice -n 15 python3 -B ../response/handoff.py --send "$MODEL" |
    nice -n 15 python3 -B test_multiply.py --actual >amd-products.json
python3 -B check_read.py amd
