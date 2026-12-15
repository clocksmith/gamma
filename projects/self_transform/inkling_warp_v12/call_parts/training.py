"""Commit only the set of value hashes from supervised fitting records."""
import sys,json,hashlib
from pathlib import Path


def pin(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()


def digest(text):return hashlib.sha256(text.encode()).hexdigest()


def build(d,ix):
    if set(d)!={'fit','dev'} or pin(d)!=ix['inputs']:raise ValueError('fit inputs')
    if any(set(r)!=set(('case','ids','text')) for r in d['dev']):raise ValueError('unexpected label')
    values=[]
    for row,meta in zip(d['fit'],ix['cases']['fit'],strict=True):
        if row['case']!=meta['case'] or row['action']!=meta['action']:raise ValueError('identity')
        fields=[row['action']]+[k+'='+v for k,v in row['args']]
        if digest('|'.join(fields))!=meta['answer']:raise ValueError('target digest')
        values.extend(digest(v) for _,v in row['args'])
    return dict(inputs=ix['inputs'],cases=len(d['fit']),observations=len(values),hashes=sorted(set(values)))


if __name__=='__main__':
    ix=json.loads((Path(__file__).resolve().parent/'../slot_calls/slot-layout.json').read_bytes())
    print(json.dumps(build(json.loads(Path(sys.argv[1]).read_bytes()),ix),indent=1,sort_keys=True))
