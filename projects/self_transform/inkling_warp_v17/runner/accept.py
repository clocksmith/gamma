"""Seal the adjudicated open development items before ordering. No model outputs."""
from pathlib import Path
from prepare import read,check_text,key,dataset,check_balance,save,IDS,FAMILIES,digest
import sys
def make(where,dest):
    def raw(d,f):
        return read(where/d/(f+'.json'))
    a,b,c,d,e='writer','judge','resolve','writer2','judge2'
    roles,first=dataset(where/a)
    z=key(raw(a,'decision'))
    y=key(raw(b,'decision'))
    assert z==y
    review=raw(b,'unclear')
    disputed=raw(c,'decision')
    unresolved=raw(c,'unclear')
    redo=set(review)
    assert set(disputed)==redo==set(raw(c,'reasons')) and len(redo)==6
    assert set(unresolved)<=redo
    assert len([j for j in redo if disputed[j]!=z[j]])==3
    assert len(unresolved)==4
    second=raw(d,'items')
    assert sorted(t['id'] for t in second)==IDS
    assert {t['id'] for t in second if first[t['id']]!=t}==redo
    author=key(raw(d,'decision'))
    judge2=raw(e,'decision')
    assert set(judge2)==redo
    assert not raw(e,'unclear')
    for i in IDS:
        assert author[i]==(judge2[i] if i in redo else y[i])
    rules=raw(a,'rules')
    assert sorted(rules)==FAMILIES and all(len(t)==2 and all(check_text(x) for x in t) for t in rules.values())
    check_balance(author)
    dest.mkdir()
    for f,t in [('jobs',raw(a,'jobs')),('items',second),('rules',rules),('decision',author)]:
        x=save(dest/(f+'.json'),t)
        print(x,f+'.json')
    assert dataset(dest)[0]==roles
    records=''
    for g in [a,b,c,d,e]:
        for name in ['jobs.json','items.json','rules.json','timing.json','decision.json','score.py','unclear.json','reasons.json']:
            p=where/g/name
            if p.exists():records+=digest(p.read_bytes())+'  '+g+'/'+name+'\n'
    with (dest/'inputs.sha256').open('x') as f:f.write(records)
if __name__=='__main__':
    if not __debug__:raise SystemExit("Enable assertions")
    make(*map(Path,sys.argv[1:]))
