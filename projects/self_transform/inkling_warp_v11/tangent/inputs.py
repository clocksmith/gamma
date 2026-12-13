"""Retain only the public training material for this diagnostic."""
import json,sys
from pathlib import Path
panels=json.loads(Path(sys.argv[1]).read_text())
out={g:dict(rule=p['rule'],fit=p['fit']) for g,p in panels.items()}
assert len(out)==5 and all(len(p['fit'])==48 for p in out.values())
print(json.dumps(out,sort_keys=True))
