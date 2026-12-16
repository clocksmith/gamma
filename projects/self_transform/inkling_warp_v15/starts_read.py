"""Grader-side reconstruction of the public experiment's token-only reading plan."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from desks import INPUT,key
from field_data import states


def layout(folder,capture):
    states(folder,capture)
    source=json.loads((folder/'slot-inputs.json').read_bytes())
    previous=json.loads((capture/'features.json').read_bytes())
    assert key(source)==INPUT
    out=[]
    for part in ('fit','dev'):
        last=previous['batches'][part]
        ids={r['case']:r['ids'] for r in source[part]}
        for entry in last['batches']:
            prompts=[ids[k] for k in entry['keys']]
            marks=[last['calls'][k] for k in entry['keys']]
            assert key(prompts)==entry['ids'] and len(prompts)==len(marks)==16
            out.append(dict(ids=prompts,positions=marks,nodes=entry['nodes'],checksum=entry['sha']))
    assert len(out)==24
    return json.dumps(out,sort_keys=True,separators=(',',':')).encode()


if __name__=='__main__':
    data=layout(*map(Path,sys.argv[1:3]))
    print(len(data),sha256(data).hexdigest())
    with open(sys.argv[3],'xb') as f:f.write(data)
