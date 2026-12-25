#!/bin/bash
# "Another model answers too": every step, run on Mars in this order. The coordinator starts each one. A step stops at its first error.
#   pins                 Orin gets a folder of its own with the worker and the made-up questions. No Spider question yet
#   start practice       finish practice       sixteen made-up questions. Prints seconds a question, memory, tokens and the hours for 1,217
#   start full           finish full           Gemma's 1,217 answers. Only `start full` sends Spider's questions. `finish full` checks the
#                                              hashes here and then deletes the folder on Orin
#   mark                 Suby marks Gemma's answers
#   read                 the verdict and the report
# At any time: look NAME (the end of the log)    stop NAME (unloads the model and ends)    clean (deletes the folder on Orin after a stopped run)
# PAUSE is the seconds between two questions, 0 unless given. `run/` holds Spider's queries and is never published.
# It takes G1's prompts and the made-up questions from version 3's run/, which version 3's `make` has checked. Version 3 stays as it is.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
orin=${ORIN:-orin} suby=${SUBY:-suby} name=${2:-} job=deco-scratch/tri1-g2-gemma sql=../tri1-g1-sql v3=../v3
project=${PROJECT:-$HOME/deco-scratch/gamma-tri1/projects/self_transform} g1=${G1:-$HOME/deco-scratch/tri1-g1}/run
signals=$project/error_signals quick=$project/lora_function/quick/sql
export PYTHONDONTWRITEBYTECODE=1
far() { ssh -o BatchMode=yes "$@"; }
send() { scp -q -o BatchMode=yes "$@"; }
stop() { echo "$1"; exit 1; }
known() { case $name in practice|full) ;; *) stop "which run: practice or full?";; esac; }
pinned() { test "$(grep "  $2\$" "$signals/PINS.sha256" | cut -d' ' -f1)" = "$(shasum -a 256 "$1" | cut -d' ' -f1)" || stop "$1 is not G1's $2"; }
code() { shasum -a 256 gemma.py gemma.sh read_gemma.py sides.py steps.sh "$v3/twice.py" "$v3/hours.py" "$v3/pairs.py" ../v2/costs.py; }
sealed() { code | cmp -s - run/CODE.sha256 || stop "the code changed after 'pins'"; }
bus='export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)};'  # so that systemctl --user is found over ssh
idle() { [[ $(far "$orin" "$bus systemctl --user is-active g2-gemma-practice g2-gemma-full" || true) =~ ^(inactive|failed|unknown)[[:space:]]+(inactive|failed|unknown)$ ]]; }

case ${1:-} in
pins)
    test ! -e run/practice || stop "the practice run is done, so the pins stay"
    pinned "$g1/development-requests.jsonl" development-requests.jsonl
    pinned "$v3/run/examples.jsonl" examples.jsonl
    for f in requests examples; do pinned "$v3/run/practice-made/practice-$f.jsonl" "practice-$f.jsonl"; done
    far "$orin" "mkdir -p deco-scratch && mkdir -p -m 700 $job && test ! -e $job/practice.log" || stop "a practice run has started on Orin: finish it, or clean"
    rm -rf run && mkdir -p run/orin
    cp -p gemma.py gemma.sh "$v3"/run/practice-made/practice-{requests,examples}.jsonl run/orin/
    cp -p "$g1/development-requests.jsonl" run/orin/full-requests.jsonl
    cp -p "$v3/run/examples.jsonl" run/orin/full-examples.jsonl
    (cd run/orin && shasum -a 256 -- *) > run/PINS.sha256
    send run/PINS.sha256 run/orin/gemma.py run/orin/gemma.sh run/orin/practice-requests.jsonl run/orin/practice-examples.jsonl "$orin:$job/"
    code > run/CODE.sha256
    shasum -a 256 run/PINS.sha256 run/CODE.sha256 ;;
start)
    known; sealed
    [[ ${PAUSE:-0} =~ ^[0-9]+([.][0-9]+)?$ ]] || stop "PAUSE is a number of seconds"
    test "$name" = practice || test -e run/practice/pairs.json || stop "practice has not finished"
    idle || stop "a run of ours is still going on Orin, or Orin does not say"
    test "$name" = practice || send run/orin/full-requests.jsonl run/orin/full-examples.jsonl "$orin:$job/"
    far "$orin" "$bus cd $job && systemd-run --user --collect --property=TimeoutStopSec=300 --unit=g2-gemma-$name --setenv=PAUSE=${PAUSE:-0} --working-directory=\"\$PWD\" bash gemma.sh $name" ;;
look)
    known
    far "$orin" "cd $job && tail -n 6 $name.log; cat $name.status 2>/dev/null || echo 'no status yet'" ;;
stop)
    known
    far "$orin" "$bus systemctl --user stop g2-gemma-$name; cd $job && tail -n 3 $name.log" ;;
clean)
    idle || stop "a run of ours is still going on Orin, or Orin does not say: stop it first"
    far "$orin" "rm -rf $job && test ! -e $job"
    echo "the folder on Orin is gone. After that, 'pins' starts anew: move run/ away first if practice was finished" ;;
finish)
    known; sealed
    test ! -e "run/$name" || stop "run/$name exists"
    status=$(far "$orin" "cat $job/$name.status") || stop "$name is still running, or never started"
    far "$orin" "cat $job/$name.log" > "run/$name.log"
    tail -n 10 "run/$name.log"
    test "$status" != 11 || echo "SOMEBODY ELSE USES gemma4:26b, so it stays loaded on Orin. Don't unload it"
    test "$status" = 0 || stop "$name ended with status $status. Its questions are still on Orin until 'clean'"
    rm -rf "run/$name.new" && mkdir "run/$name.new"
    send "$orin:$job/$name/answers.jsonl" "$orin:$job/$name/records.jsonl" "$orin:$job/$name/receipt.json" "run/$name.new/"
    (cd "run/$name.new" && python3 -c "
import hashlib, json, sys
r, lines = json.load(open('receipt.json')), lambda f: [json.loads(x)['id'] for x in open(f)]
for f in ('answers.jsonl', 'records.jsonl'):
    assert hashlib.sha256(open(f, 'rb').read()).hexdigest() == r[f.split('.')[0]], f
want = lines('../orin/$name-requests.jsonl')
assert r['count'] == len(want) and sorted(want) == sorted(lines('answers.jsonl')) == sorted(lines('records.jsonl')), 'other questions'
print(r['count'], 'answers,', r['not_ended'], 'cut at', r['answer_cap'], 'tokens, model', r['digest'][:12], ', Ollama', r['ollama'], ', scores', r['scores'])")
    if test "$name" = practice; then
        cp -p "$quick/grade.py" "$v3/run/practice-made/DATABASES.sha256" run/
        PYTHONPATH=run python3 "$v3/pairs.py" "$g1/practice/answers.jsonl" run/practice.new/answers.jsonl "$v3/run/practice-made/practice-groups.json" "$v3/run/practice-made/databases" run/practice.new/pairs.json
        python3 run/grade.py "$v3/run/practice-made/practice-key.jsonl" "$v3/run/practice-made/databases" run/practice.new/marks.json gemma=run/practice.new/answers.jsonl
    else
        far "$suby" "mkdir -p $job && rm -f $job/pairs.json"
        send "$v3/pairs.py" "$suby:$job/"
        send "$g1/development/answers.jsonl" "$suby:$job/first-answers.jsonl"
        send run/full.new/answers.jsonl "$suby:$job/gemma-answers.jsonl"
        far "$suby" "cd $job && PYTHONPATH=$sql/out python3 -B pairs.py first-answers.jsonl gemma-answers.jsonl $sql/out/development-groups.json $sql/spider_raw/spider_data/database pairs.json"
        send "$suby:$job/pairs.json" run/full.new/pairs.json
    fi
    mv "run/$name.new" "run/$name"
    test "$name" = practice || { far "$orin" "rm -rf $job && test ! -e $job"; echo "the folder on Orin is gone"; } ;;  # last, so that a step that failed before may be done again
mark)
    test -e run/full/pairs.json || stop "first: finish full"
    test ! -e run/full/marks.json || stop "marked already"
    far "$suby" "cd $job && python3 -B $sql/out/grade.py $sql/out/development-key.jsonl $sql/spider_raw/spider_data/database gemma-marks.json gemma=gemma-answers.jsonl"
    send "$suby:$job/gemma-marks.json" run/full/marks.json ;;
read)
    sealed
    test -e run/full/marks.json || stop "first: mark"
    test ! -e run/read.json || stop "read already"
    (cd "$g1/development" && shasum -a 256 -c -s "$signals/evidence/development.sha256") || stop "not G1's published files"
    PYTHONPATH="$signals" python3 read_gemma.py "$g1/development" run/full "$signals/evidence/development.json" > run/read.new
    mv run/read.new run/read.json
    cat run/read.json ;;
*) sed -n '2,13p' "$0"; exit 2 ;;
esac
