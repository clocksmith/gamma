#!/bin/bash
set -euo pipefail
work=$(mktemp -d)
trap 'rm -f "$work/check" "$work/log" "$work/digest";rmdir "$work"' EXIT
cc -std=c11 -O3 -Wall -Wextra -Werror exhaustive.c -o "$work/check"
nice -n 10 "$work/check" 2>"$work/log" | shasum -a 256 >"$work/digest" || { cat "$work/log";exit 1; }
python3 -B - "$work" <<'PY'
import json,sys
from pathlib import Path
tmp=Path(sys.argv[1])
v=json.loads((tmp/'log').read_text())
p=json.loads(Path('second.json').read_text())
v['digest']=(tmp/'digest').read_text().split()[0]
assert v['digest']==p['bytes'] and v['positive_and_zero']==p['nonnegative_pairs']
assert v['outside_checked']==(63488-8704)*13313
print(json.dumps(v,indent=2))
PY
