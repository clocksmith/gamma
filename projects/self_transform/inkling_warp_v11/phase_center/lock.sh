#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md lock.sh setup.sh measure_center.py judge_center.py boundary.c partitions.py test_center.py tables_center.py ../phase_many/{serve_counts.py,assess.py,sources.py,strides.c,LOCK.sha256,RECEIPT.sha256} ../phase_groups/{all2.bin,all3.bin,all4.bin,enumeration.json,check_prices.py,RECEIPT.sha256}
shasum -a 256 ../phase_fourth/{fourth.py,provider.py,fourth.json,LOCK.sha256}
shasum -a 256 ../phase_bank/{blocks.c,library.py,LOCK.sha256}
shasum -a 256 ../phase_prices/{profiles.json,profile2.bin,profile3.bin,profile4.bin,LOCK.sha256}
shasum -a 256 ../phase_four/{ENUM.sha256,classes.json,counts.json}
shasum -a 256 ../native_gauge/{project.py,axes.py,measured/projections.json}
shasum -a 256 ../native_phase/{native.py,choices.py,cells.c} ../native/promoted.h
shasum -a 256 ../peft_live/{public_data.py,receipts/item-09.json} ../peft_check/{compare.py,pins.json,results.json}
shasum -a 256 ../native_library/{three.c,coords.py,bank.py,measured/3-*.json}
shasum -a 256 ../factor_entropy/{codec.py,code.c,experiment.py,measured/{1,2,6}.json}
