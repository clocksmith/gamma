#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md setup.sh lock.sh assess.py deploy.py labels.py test_fleet.py install.c writer.py reader.py decoder.bin
shasum -a 256 ../phase_four/{turns.json,classes.json}
shasum -a 256 ../phase_groups/{LOCK.sha256,enumeration.json,physical.json,all2.bin,all3.bin,all4.bin}
shasum -a 256 ../phase_many/{LOCK.sha256,sources.py,strides.c,verdict.json,observed/inventory.json}
(cd ../phase_many;bash lock.sh|cmp - LOCK.sha256)
(cd ../phase_groups;bash lock.sh|cmp - LOCK.sha256)
