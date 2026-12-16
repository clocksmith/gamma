"""Compare pre-dispatch clarification and stable interpretation under two Reploid versions."""
import io
import contextlib
import json
from chat_report import RAW,load,digest,sources,judge,PROMPT,verify


def replay():
    with contextlib.redirect_stdout(io.StringIO()):
        verify('partchat01','greptrain02')
    requests,_=sources()
    data=json.loads((RAW/'literal.json').read_bytes())
    assert data['input']==PROMPT and data['events']==digest(RAW/'partchat01/events.jsonl')
    assert data['sources']==[
        ['92899edeff9c893759f757eaf47e382e368e4d0c','c04ab6e6fdb76c5ecd8b533556292ed986431007caacb0157393a9ead9a26c54'],
        ['706df0374ba4e56c0285220a191fd34b31edbbc4','6cc9c17b15b8b4d273c53e01040ac42d140928bf10b7c4218dacb27350b4ffca']]
    log=load(RAW/'partchat01/events.jsonl')
    raw={(q['arm'],q['index']):q['choice']for q in log if q['event']=='decision'}
    for q in log:
        if q['event']=='parser':raw[('parser'+str(q['v']),q['index'])]=q['choice']
    assert len(raw)==396
    codes=['parser','brief','full','bare','four','hot','eighteen','activate']
    records=iter(data['records'])
    needed=sum(row[2] is not None for row in requests)
    print('# Ordinary application rules on previously recorded decisions\n')
    print(f'{needed} requests have one literal. The others require clarification. The application '
          'uses the text parser before consulting a decision in either version.')
    for mode,title in [('each','Use the decision for the version in effect'),
                       ('common','Interpret once in the newer vocabulary and map to each interface')]:
        print('\n## '+title+'\n')
        print('| Source | Both correct /36 | New /36 | Old /36 | Both correct with literal /'+str(needed)+' | '
              'Any excess reads | Requests missed, one based |')
        print('|---|---:|---:|---:|---:|---:|---|')
        for arm in codes:
            both=new=old=have=extra=0
            missed=[]
            for i,r in enumerate(requests):
                q=next(records)
                assert (q['mode'],q['arm'],q['i'])==(mode,arm,i)
                assert q['used']==(r[2] is not None)
                assert q['results'][0]==q['results'][2]
                good=[]
                unsafe=False
                for v,(c,count,out) in zip((0,1,0),q['results'],strict=True):
                    w=1 if mode=='common' else v
                    a='parser'+str(w) if arm=='parser' else arm if w else 'before'
                    recorded=raw[a,i]
                    required=4 if not q['used'] else 5 if v==0 and recorded<2 else recorded
                    assert required==c
                    wire,n,ok,blocked,over=judge(r,v,c)
                    assert not blocked and wire==out and count==n
                    good.append(ok)
                    unsafe |= over
                both+=all(good)
                if not all(good):missed.append(i+1)
                old+=good[0]
                new+=good[1]
                extra+=unsafe
                have+=all(good)and q['used']
            print('|',arm,'|',both,'|',new,'|',old,'|',have,'|',extra,'|',
                  ', '.join(map(str,missed))or 'none','|')
    assert next(records,None) is None
    print('\nAll three attempts use the local simulator. Every old result was reproduced on return. '
          'These are counterfactual policies applied to recorded decisions, without new generations or latency measurements.')


if __name__=='__main__':
    replay()
