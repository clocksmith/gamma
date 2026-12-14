#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md index_two.py driver.py complete.py check_prices.py lock.sh run.sh
shasum -a 256 ../phase_four/{ENUM.sha256,products.cpp,classes.json,groups.txt,recount.py,cross_group.py,counts.json}
shasum -a 256 ../phase_prices/{profiles.py,profiles.json}
shasum -a 256 ../phase_many/{serve_counts.py,assess.py,LOCK.sha256}
