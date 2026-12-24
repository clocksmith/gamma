#!/bin/bash
# Every step of G1, run on Mars in this order. The coordinator starts each one. A step stops at its first error and never overwrites.
#   draw                 Suby draws the questions. The keys stay there, the prompts come here
#   pins                 Jupiter gets one folder with every file, checked against PINS.sha256. Publish that file before `start development`
#   start practice       finish practice       sixteen made-up questions, marked here. Their log gives the largest memory and the seconds
#   start development    finish development    mark development    read development
#   start fresh          finish fresh    lock    mark fresh    read fresh        only if the gate opened. Publish the hash that `lock` prints
# `finish` copies a run that ended with status 0 and checks on Suby which queries run, without a key. MODEL is the checkpoint folder on Jupiter,
# LANES the questions side by side, 12 unless given. Copies go to run/, which holds Spider's questions and is never published.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
suby=${SUBY:-suby} jupiter=${JUPITER:-128} sql=deco-scratch/tri1-g1-sql job=deco-scratch/tri1-g1 name=${2:-}
runner=${RUNNER:-$HOME/deco-scratch/tri1-gpu-runner/round2} quick=${PROJECT:-$HOME/deco-scratch/gamma-tri1/projects/self_transform}/lora_function/quick/sql
export PYTHONDONTWRITEBYTECODE=1
# scp and not rsync, which skips a changed file of the same size and second.
far() { ssh -o BatchMode=yes "$@"; }
send() { scp -q -o BatchMode=yes "$@"; }
stop() { echo "$1"; exit 1; }
known() { case $name in practice|development|fresh) ;; *) stop "which run: practice, development or fresh?";; esac; }
opened() { python3 -c "import json,sys; sys.exit(not json.load(open('run/development/read.json'))['verdict']['passed'])" 2>/dev/null || stop "the development gate has not opened"; }

case ${1:-} in
draw)
    test ! -e run || stop "run/ exists"
    far "$suby" "mkdir -p $sql && cd $sql && test ! -e out && cp -p ../tri-1b-sql/requests.jsonl ../tri-1b-sql/examples.jsonl . && ln -sfn ../tri-1b-sql/hf hf && ln -sfn ../tri-1b-sql/spider_raw spider_raw"  # a draw that failed may be started again
    send draw.py runs.py "$quick/build.py" "$quick/build2.py" "$quick/grade.py" "$suby:$sql/"
    far "$suby" "cd $sql && python3 -B draw.py out && cp -p grade.py runs.py out/"
    mkdir run
    send "$suby:$sql/out/*-requests.jsonl" "$suby:$sql/out/*-groups.json" "$suby:$sql/out/DRAW.sha256" run/
    (cd run && grep -v -e '-key.jsonl$' -e DATABASES DRAW.sha256 | shasum -a 256 -c -s) || stop "the copies differ" ;;
pins)
    far "$jupiter" "mkdir -p $job && test ! -e $job/practice.log" || stop "the practice run has started, so the pins stay"
    rm -rf run/jupiter run/practice-made
    PYTHONPATH="$quick" python3 practice.py run/practice-made
    mkdir run/jupiter
    cp -p record.py g1.sh "$runner/quick.py" "$runner/shared.py" run/practice-made/practice-requests.jsonl run/practice-made/practice-examples.jsonl run/development-requests.jsonl run/fresh-requests.jsonl run/jupiter/
    (cd run/jupiter && shasum -a 256 -- * > ../own && sort -k2 ../own ../../RUNNER.sha256 > PINS.sha256 && rm ../own)
    far "$jupiter" "cd $job && cp -p $(awk '{printf "../quick-sql-3/%s ", $2}' RUNNER.sha256) ."
    send run/jupiter/* "$jupiter:$job/"
    far "$jupiter" "cd $job && sha256sum --quiet -c PINS.sha256"
    shasum -a 256 run/jupiter/PINS.sha256 ;;
start)
    known; : "${MODEL:?the checkpoint folder on Jupiter}"
    test "$name" = practice || test -e run/practice/receipt.json || stop "practice has not finished"
    test "$name" != fresh || opened
    far "$jupiter" "cd $job && systemd-run --user --unit=g1-$name --setenv=MODEL='$MODEL' --setenv=LANES=${LANES:-12} --working-directory=\"\$PWD\" bash g1.sh $name" ;;
finish)
    known
    test ! -e "run/$name" || stop "run/$name exists"
    code=$(far "$jupiter" "cat $job/$name.status") || stop "$name is still running, or never started"
    far "$jupiter" "tail -n 5 $job/$name.log"
    test "$code" = 0 || stop "$name ended with status $code"
    send -r "$jupiter:$job/$name" run/
    (cd "run/$name" && python3 -c "
import hashlib, json
r = json.load(open('receipt.json'))
for f in ('answers.jsonl', 'records.jsonl', 'states.f16'):
    assert hashlib.sha256(open(f, 'rb').read()).hexdigest() == r[f.split('.')[0]], f
print(r['count'], 'answers, largest memory', r['largest_memory_gb'], 'GB, seconds', round((r['decode_ns'] + r['prefill_ns'])/1e9), 'read again', r['again'])")
    if test "$name" = practice; then
        cp -p run/practice-made/practice-groups.json run/practice/groups.json
        cp -p "$quick/grade.py" runs.py run/practice-made/
        python3 run/practice-made/runs.py run/practice/answers.jsonl run/practice/groups.json run/practice-made/databases run/practice/runs.json
        python3 run/practice-made/grade.py run/practice-made/practice-key.jsonl run/practice-made/databases run/practice/marks.json written=run/practice/answers.jsonl
    else
        cp -p "run/$name-groups.json" "run/$name/groups.json"
        send "run/$name/answers.jsonl" "$suby:$sql/out/$name-answers.jsonl"
        far "$suby" "cd $sql/out && python3 -B runs.py $name-answers.jsonl $name-groups.json ../spider_raw/spider_data/database $name-runs.json"
        send "$suby:$sql/out/$name-runs.json" "run/$name/runs.json"
    fi ;;
lock)
    opened
    python3 read_g1.py lock run/development run/fresh ;;
mark)
    known; test "$name" != practice || stop "finish marks the practice run"
    test "$name" != fresh || test -e run/fresh/lists.json || stop "lock the lists first"
    test ! -e "run/$name/marks.json" || stop "marked already"
    far "$suby" "cd $sql/out && python3 -B grade.py $name-key.jsonl ../spider_raw/spider_data/database $name-marks.json written=$name-answers.jsonl"
    send "$suby:$sql/out/$name-marks.json" "run/$name/marks.json" ;;
read)
    known; test "$name" != practice || stop "nothing is read from the practice run"
    test ! -e "run/$name/read.json" || stop "read already"
    if test "$name" = fresh; then python3 read_g1.py fresh run/development run/fresh; else python3 read_g1.py development run/development; fi > "run/$name/read.new"
    mv "run/$name/read.new" "run/$name/read.json"
    cat "run/$name/read.json" ;;
*) sed -n '2,8p' "$0"; exit 2 ;;
esac
