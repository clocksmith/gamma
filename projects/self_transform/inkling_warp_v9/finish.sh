source settings.sh demos.json
nice -n 10 python3 -B compare.py retrieve > retrieved.json
python3 -B recount.py > screen.json
sha256sum -c EXTRA.sha256
python3 -B build_two.py
node compile_two.mjs
cmp dense.bin dense_check.bin
nice -n 10 python3 -B diagnose.py > extra.json
