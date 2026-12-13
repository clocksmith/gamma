source settings.sh dev.json
node compile.mjs
nice -n 10 python3 -B compare.py fit > choices.json
nice -n 10 python3 -B compare.py parity > parity.json
nice -n 10 python3 -B compare.py dev > primary.json 2> deviation.txt
