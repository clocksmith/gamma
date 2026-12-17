"""Write a network-independent viewer using only public, already scored records."""
from pathlib import Path
from hashlib import sha256
import json
import sys

HERE=Path(__file__).resolve().parent
pins={"comparison":"346226f793c087124a274294e7f72c70b120316062034a9d60fab3ef67bf5195",
      "stream":"d87a3374332ebf857cdfcfa08e14ee7801774d9a943e0f0bf506b6bbb0dbad83",
      "truth":"1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779",
      "jobs":"501ba8f8ee47334672f88463caf63529e1d193f2622bddac6f8f2b550a8ec3c5"}


def load(base,key):
    raw=(base/(key+'.json')).read_bytes()
    assert sha256(raw).hexdigest()==pins[key]
    return json.loads(raw)


def make(ledger,stream,out):
    data=load(ledger,'comparison')
    jobs=load(stream,'jobs')
    examples=load(stream,'stream')
    truth=load(stream,'truth')
    items=examples[320:]
    assert len(jobs)==20 and [x['id'] for x in items]==data['order']
    assert len(data['methods'])==84
    for x in items:
        assert x['turn']>=16 and 'after' not in x
        x['expected']=truth[x['id']]
    for name,m in data['methods'].items():
        assert sum(x['expected']==y for x,y in zip(items,m['answers'],strict=True))==m['later']['joint']
    pack=dict(jobs=jobs,history=examples[:320],items=items,methods=data['methods'],source=pins['comparison'])
    html=(HERE/'index.template').read_text()
    script=(HERE/'page.js').read_text()
    assert '</script' not in script and html.count('___PACK___')==1
    raw=json.dumps(pack,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<','\\u003c')
    page=html.replace('___CSS___',(HERE/'sheet.css').read_text()).replace('___JS___',script).replace('___PACK___',raw)
    with out.open('x')as f:f.write(page)
    print(out.name,out.stat().st_size,sha256(out.read_bytes()).hexdigest())


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    make(*map(Path,sys.argv[1:]))
