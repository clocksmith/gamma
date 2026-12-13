"""Recount costs, update order, inverse tests and logged margins before scoring."""
from pathlib import Path
import hashlib,statistics,struct,math,json,sys
from batches import GROUPS
from score_duel import decode,read_lines
from decision_check import FITTED,SHAPES,parse
BASE=['cee4f01dbf7c62633aa26a1784b45be273148e83dad9cb7e40e18bd04c5c537f',
      '54c40975603b20ce5abf9e4cfe6c5dd18c0246018c1c2d813f76f28a52edc752']
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):
    return decode(p.read_text())
def trace(root,g,data):
    path=root/g
    logs=list(read_lines(root/(g+'.trace.jsonl')))
    transcript=iter(logs)
    def event(kind,**kwargs):
        r=next(transcript)
        assert r['event']==kind and all(r[k]==v for k,v in kwargs.items()),(kind,kwargs,r['event'])
        return r
    event('loaded',threads=6)
    start=event('start',group=g,codes=BASE,amplitude_bytes=4608,head_bytes=9216)
    order=list(FITTED[GROUPS.index(g):]+FITTED[:GROUPS.index(g)])
    assert order==start['order'] and 0<start['expected']<=2304*3072
    assert 0<start['movement']<start['norm']
    v=0
    sizes=[]
    j=0
    while v<48:
        row=event('capture',batch=j)
        if j==0:
            grad=row['relative_gradient_error']
            assert 0<=grad<.001
        else:assert row['relative_gradient_error'] is None
        assert 0<=row['score_error']<.001 and 0<row['nodes']<=360
        sizes.append(row['n'])
        v+=row['n'];j+=1
    cache=event('cache')
    assert v==48 and cache['score_error']<.001 and len(cache['base'])==48
    assert cache['full_bytes']>cache['reduced_bytes']>0 and cache['seconds']>0
    labels=[1 if r['gold']=='YES' else -1 for r in data[g]['fit']]
    outputs=parse(g,'fit',read_lines(path/'fit.jsonl'),{r['id'] for r in data[g]['fit']})
    stored=read(path/'locked.json')
    assert set(stored)==set(order)
    charges={}
    first=None
    def count(r):
        x=[q*y for q,y in zip(r['scores'],labels,strict=True)]
        cost=math.fsum((v-2)**2 for v in x)/96
        loss=math.fsum(max(-v,0)+math.log1p(math.exp(-abs(v))) for v in x)/48
        for key,z in [('cost',cost),('loss',loss)]:assert math.isclose(r[key],z,abs_tol=1e-10)
        assert r['correct']==sum((v>0)==(s==1) for v,s in zip(r['scores'],labels,strict=True))
    def commit(x,arm,undo):
        assert x['undo']==undo and x['mode']==arm
        assert x['row']==start['amplitude'] and x['changed']==start['expected']
        assert 0<=x['crossed']<=2304*1536 and (arm=='coupling' or x['crossed']==0)
        assert 0<sum(x[k] for k in ('decode_s','preflight_s','write_s','verify_s'))<=x['seconds']
        assert x['codes'][0]==BASE[0] and (x['codes']==BASE)==undo
        assert x['compute'][0]==start['compute'][0] and (x['compute']==start['compute'])==undo
    for arm in order:
        seq=[]
        for j in range(25):
            r=event('step',arm=arm,step=j)
            count(r)
            if not j:
                if first is None:first=r['scores']
                assert r['scores']==first
            assert r['seconds']>=r['derivative_s']>0 and r['predicted']>=0
            if arm in SHAPES:
                assert r['movement']==start['movement']
                assert 0<=r['coordinates']<=1536
                commit(r['commit'],arm,False)
            else:
                assert r['damping']>0 and math.isfinite(r['movement'])
                if arm=='fixed_one':assert r['movement']<=start['movement']*1.000001
            seq.append(r)
        end=event('endpoint',arm=arm,sha=stored[arm])
        count(end)
        assert end['scores']==[outputs[arm][r['id']] for r in data[g]['fit']]
        assert end['discrepancy']<.001
        file=path/(arm+'.bin')
        assert sha(file)==stored[arm]
        assert len(file.read_bytes())==end['bytes']==dict(fixed_one=21504,rank_four=86016).get(arm,448)
        if arm in SHAPES:
            assert stored[arm]==seq[-1]['commit']['digest']
            header=struct.unpack('<4sBBBBHHHHQQ',file.read_bytes()[:32])
            assert header==(b'CS01',1,SHAPES.index(arm),23,16,2304,3072,4096,2,0x9e2ca6d475812fbb,384)
        else:
            assert all(math.isfinite(x) for x, in struct.iter_unpack('<f',file.read_bytes()))
        assert end['seconds']>=sum(a['seconds'] for a in seq)>0
        failure=sum(a['predicted']<a['cost'] and b['cost']>=a['cost'] for a,b in zip(seq,seq[1:]+[end]))
        charges[arm]=dict(fit_s=end['seconds'],final_movement=seq[-1]['movement'],
                     terminal_gap=end['discrepancy'],false_improvements=failure,
                     update_s=statistics.median(a['seconds'] for a in seq),
                     derivative_s=sum(a['derivative_s'] for a in seq))
        if arm in SHAPES:
            charges[arm]['roots']=seq[-1]['commit']['codes']
    lock=event('locked',sha=sha(path/'locked.json'))
    times={}
    for arm in ['q16',*order,'equivalent','replay']:
        r=event('evaluation',arm=arm)
        if arm in SHAPES:
            u,d=r['install'],r['inverse']
            commit(u,arm,False)
            commit(d,arm,True)
            assert u['digest']==d['digest']==stored[arm] and u['codes']==charges[arm]['roots']
            assert u['crossed']==d['crossed']
            charges[arm].update(install_s=u['seconds'],inverse_s=d['seconds'],crossed=u['crossed'])
        else:assert r['install'] is None and r['inverse'] is None
        times[arm]=[r[k] for k in ('dev_s','unrelated_s')]
        assert sum(times[arm])<=r['seconds'] and min(times[arm])>0
    restored=event('restored',codes=BASE,compute=start['compute'])
    assert max(restored['translation_difference'])<.001
    done=event('done',group=g)
    assert done['seconds']>lock['seconds'] and next(transcript,None) is None
    return dict(group=g,batches=sizes,gradient=grad,cache_s=cache['seconds'],
                cache_bytes=cache['full_bytes']+cache['reduced_bytes'],view_error=cache['score_error'],
                factor=start['amplitude'],changed=start['expected'],norm=start['norm'],arms=charges,
                evaluation=times,seconds=done['seconds'],peak_kib=max(a['rss_kib'] for a in logs))

if __name__=='__main__':
    print(json.dumps(trace(Path(sys.argv[1]),sys.argv[2],read(Path(sys.argv[3]))),indent=2,allow_nan=False))
