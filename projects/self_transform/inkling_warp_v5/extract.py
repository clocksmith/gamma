"""Extract complete decisions. Derive fixed reference from fitting records only."""
import hashlib
import json
from collections import Counter,defaultdict
from pathlib import Path
import sys

def rows(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

spec=json.loads(Path('inputs.json').read_text())
def source(r):
    return json.loads(r['messages'][1]['content'])['source']

table=defaultdict(Counter)
for r in spec['fit']:
    table[source(r)][r['label']]+=1
for q in spec['dev']:
    counts=table[source(q)]
    print(json.dumps(dict(id=q['id'],arm='lookup',text='YES' if counts['YES']>counts['NO'] else 'NO')))
base=None
for filename in sys.argv[1:]:
    log=rows(filename)
    assert log[0]['type']=='open' and log[0]['source'] in {sha(f) for f in ('qualify.mjs','edit.mjs') if Path(f).exists()}
    assert log[-1]['type']=='done' and log[-1]['end']==log[0]['start']
    for r in log:
        if r['type']=='setup':
            if base is None: base=r['base']
            assert r['base']==base
        if r['type']=='answer':
            print(json.dumps({k:r[k] for k in ('id','arm','text')}))
