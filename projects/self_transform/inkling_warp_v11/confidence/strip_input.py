from pathlib import Path
import json
rows=json.loads(Path('../data.json').read_text())
print(json.dumps([{k:r[k] for k in ('id','task','text')} for r in rows if r['split']=='fit'],indent=2))
