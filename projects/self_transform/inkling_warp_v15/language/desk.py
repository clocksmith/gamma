"""Package the two ordinary parsers and checked, open predictions for local use."""
import csv
import json
from pathlib import Path
import sys
from verify import BASE, scores


def page():
    for name,text in scores(BASE/'receipts/amd').items():
        assert text==(BASE/name).read_text()
    def read(n):return json.loads((BASE/n).read_bytes())
    with (BASE/'calls.csv').open() as f:
        index={(r['id'],r['desk']):r for r in csv.DictReader(f)}
    values=[]
    for i,(q,y) in enumerate(zip(read('requests.json'),read('author.json'),strict=True)):
        assert q['id']==y['id']
        values.append(dict(**q,h=i//2%4,key=y['truth'],machine=[index[q['id'],x] for x in ('Harbor','Studio')]))
    for q in read('followup/requests.json'):
        from referee import Spec,truth
        first,second=[truth(Spec(**read('followup/'+s+'.json')[q['id']])) for s in ('judge','author')]
        values.append(dict(**q,h=0,key=first,other=second))
    data=json.dumps(dict(rows=values,stats=read('scores.json')),ensure_ascii=True,separators=(',',':')).replace('<',r'\u003c')
    script='\n'.join((BASE/name).read_text().replace('export function ','function ').replace(
        "import {ordinary} from './ordinary.mjs';",'') for name in ('ordinary.mjs','clauses.mjs'))
    assert '</script>' not in script.lower()
    return (BASE/'desk.html').read_text().replace('__ROUTE_CODE__',script).replace('__ROUTE_DATA__',data)


if __name__=='__main__':
    Path(sys.argv[1]).write_text(page())
