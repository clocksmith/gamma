"""Deterministic solutions for the explicitly structured contracts."""
from datetime import date,timedelta
from collections import Counter
import json,re

def rule(t,text):
    if t=='schema':
        try: v=json.loads(text)
        except json.JSONDecodeError: return False
        return (type(v) is dict and set(v)=={'name','count'} and type(v['name']) is str
                and type(v['count']) is int and v['count']>=0)
    if t=='time':
        a,b=[date.fromisoformat(x) for x in re.findall(r'\d{4}-\d{2}-\d{2}',text)]
        return sum((a+timedelta(days=i)).weekday()<5 for i in range(1,(b-a).days+1))>2
    if t=='policy':
        x,y,z=re.fullmatch(r'Case \d+\. Store reports (paid|failed)\. Bank reports (paid|failed)\. Signed override: (absent|present)\.',text).groups()
        return x!=y and z=='absent'

hits=Counter()
for r in json.load(open('cases.json')):
    if r['part']!='dev':continue
    v=rule(r['t'],r['text'])
    if v is not None:
        assert v==(r['gold']=='YES')
        hits[r['t']]+=1
assert hits==dict(schema=8,policy=8,time=8)
print(json.dumps(hits,sort_keys=True))
