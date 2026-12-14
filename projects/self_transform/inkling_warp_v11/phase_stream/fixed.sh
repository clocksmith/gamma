#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md fixed.sh setup.sh wide.c receive.c writer.py reader.py experiment.py test_stream.py estimate_stream.py
shasum -a 256 ../phase_center/partitions.py ../phase_fleet/{LOCK.sha256,deploy.py} ../phase_channel/{LOCK.sha256,turn.c,learn.py,limits.json,reference.py}
(cd ../phase_fleet;bash lock.sh|cmp - LOCK.sha256)
(cd ../phase_channel;bash lock.sh|cmp - LOCK.sha256)
