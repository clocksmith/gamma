"""Generate a standalone local reader of the four actual skill files on public draft states."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import sys

from adjudicate import CHECKS
from report import ROOT, score
from replay import MODEL, SAMPLES


def show(folder, target):
    data=score(folder)
    assert data['fit_allowed'] and data==json.loads((folder/'scores.json').read_bytes())
    def encode(raw):return base64.b64encode(raw).decode('ascii')
    def load(name):return json.loads((ROOT/name).read_bytes())
    requests=load('requests.json')
    key=load('judge.json')
    labels=json.loads((folder/'files/all.json').read_text())
    traces=json.loads((folder/'files/trace.json').read_text())
    traces=traces['scores']
    programs={m:[(folder/'files'/m/(k+'.rvp')).read_bytes() for k in CHECKS] for m in traces}
    x=(folder/'files/features.f32').read_bytes()
    assert sha256(x).hexdigest()==data['review']['ordered_sha256'] and len(x)==len(requests)*SAMPLES
    entries=[]
    for i,q in enumerate(requests):
        read=x[i*SAMPLES:(i+1)*SAMPLES]
        entries.append(dict(**q,state=encode(read),sha=sha256(read).hexdigest(),target=key[q['id']],
             values={k:v[i] for k,v in traces.items()},labels={k:v[q['id']] for k,v in labels.items()}))
    obj=dict(rows=entries,files={k:[encode(b) for b in files] for k,files in programs.items()},
             digests={k:[sha256(b).hexdigest() for b in files] for k,files in programs.items()},
             model=MODEL,stats={k:v['case_exact'] for k,v in data['quality'].items()},
             cost=data['estimate_only'],code=data['application_ms']['total']/data['application_ms']['n'],
             read=data['review']['methods']['suffix']['private_read_ms']['median'],
             change=data['host_ms']['cycle']['median'])
    text=json.dumps(obj,ensure_ascii=True,separators=(',',':')).replace('<',r'\u003c')
    page=(ROOT/'show.html').read_text()
    assert page.count('__DATA__')==1
    with target.open('x') as f:f.write(page.replace('__DATA__',text))


if __name__=='__main__':show(*map(Path,sys.argv[1:]))
