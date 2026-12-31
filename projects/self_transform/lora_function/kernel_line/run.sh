#!/bin/bash
# The whole run: check the pinned files, probe the GPU, two rounds, verdict. Put the author's three task files in tasks/.
# usage: PYTHON=/path/to/python ./run.sh   on a machine with nothing else running
cd "$(dirname "$0")" || exit 1
P=${PYTHON:?set PYTHON}
[ -e out.txt ] && { echo "out.txt is there already: a run is never overwritten"; exit 1; }
sha256sum -c pinned.sha256 || exit 1
uptime > machine.txt
timeout 90 "$P" -I probe.py | tee -a machine.txt; [ "${PIPESTATUS[0]}" = 0 ] || { echo "probe failed"; exit 1; }
"$P" oneline.py tasks/*.json --device cuda --rounds 2 --stop-min 40 > out.txt 2> err.txt
uptime >> machine.txt
"$P" verdict.py out.txt tasks/*.json > verdict.txt; cat verdict.txt
