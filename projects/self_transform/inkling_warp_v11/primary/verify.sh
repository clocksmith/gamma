#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=../query:../coupling:../signed:../duel:.. PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
shasum -a 256 -c PRIMARY.sha256
bash -n first.sh
python3 -B -m unittest test_first test_table_signed test_signed test_decisions test_table_cs test_query_score
if [[ "$#" == 0 ]];then exit 0;fi
kind=$1
case "$kind" in
    signed|coupling|query) ;;
    *) exit 2;;
esac
(cd "../$kind"; bash lock.sh|cmp - LOCK.sha256)
for g in solo-S2 binding-S2 solo-S4 binding-S4 binding-S1;do
    if [[ $kind == coupling ]];then
        python3 -B ../coupling/trace_check.py ../coupling/runs "$g" ../duel/panels.json | python3 ../duel/replay_score.py "../coupling/runs/$g.receipt.json"
    elif [[ $kind == query ]];then
        python3 -B ../query/query_audit.py "$g" ../query/runs ../duel/panels.json | python3 ../duel/replay_score.py "../query/runs/$g.receipt.json"
    fi
done
python3 -B snapshot.py "$kind" |cmp - "../$kind/PRIMARY.md"
