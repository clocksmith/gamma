"""Reconcile a split GPU/host bank with full prompt references and native execution."""
import json
from pathlib import Path
import sys
from statistics import median
from warm_report import RAW,ST14,ARMS,digest,sequence,load,read
from resident_plan import unpack

SIZE=7835222016


def profile():
    """Only if one fixed set passed under all three treatments can it advance."""
    for name in ('base','fresh'):
        ok=True
        for program in ARMS:
            f='resident01_tailuniform' if name==program=='fresh' else 'transfer01_'+name+program
            path=RAW/(f+'.score.json')
            ok &= path.exists() and read(path)['totals']['pass_native']==16
        if ok:
            b=RAW/('resident01_uniform.bin' if name=='fresh' else 'transfer01_plain.bin')
            assert all(len(v)==64 for v in unpack(b.read_bytes()))
            return dict(calibration=name,digest=digest(b)),b
    raise ValueError('no shared bank')


def rows(x,n,tail):
    assert x['inputs']==n*48 and x['totalRoutes']==48*8*(n+tail)
    assert x['tail']==48*tail and x['inputs']>=x['prompt']>0
    assert x['idsToDevice']==x['idsToHost']==32*x['inputs']
    assert x['miss']+x['resident']==x['totalRoutes'] and x['resident']>=8*x['tail']
    assert x['groups']>=x['prompt'] and x['groups']<=x['prompt']*6
    assert x['moved']<=x['miss']<=8*x['inputs']
    assert 4478976*x['moved']<=x['upload']<=8211456*x['moved']
    hi,r=divmod(x['upload']-4478976*x['moved'],8211456-4478976)
    assert not r and 0<=hi<=x['moved']
    assert len(x['order'])==64


def same(x,y,keys):
    for k in keys.split():
        assert x[k]==y[k],(x.get('arm'),x.get('case'),k,x[k],y[k])


def report(label):
    assert __debug__
    path=RAW/label
    sample=label.endswith('check')
    assert (path/'status').read_text().strip()=='0'
    guard=(path/'guard').read_text()
    assert all(k in guard for k in ('child rc=0','release free','PREFLIGHT_OK'))
    assert 'WATCHDOG KILL' not in guard and guard.count('inkling=active')==guard.count('"offering":true')==2
    data=load(path/'events.jsonl')
    warm=load(RAW/'warm01/events.jsonl')
    narrow=load(RAW/'narrow01/events.jsonl')
    def get(kind,arm=None,src=data):
        return [x for x in src if x['event']==kind and (arm is None or x['arm']==arm)]
    def one(*args):
        a,=get(*args)
        return a
    def find(src,a,i,r):
        v,=[x for x in get('serve',a,src) if x['index']==i and x['round']==r]
        return v
    assert data[-1]==one('complete') and data[0]['study']=='partition'
    assert data[0]['variant']=='prompt-full-tail64'
    assert all(x.get('peak',0)<=13*2**30 and x.get('rejected',0)==0 and
               x.get('gttFree',12*2**30)>=12*2**30 and x.get('ramAvailable',32*2**30)>=32*2**30 for x in data)
    same(one('setup'),warm[0],'node packet gpu hash arch vendor mode')
    assert [p['arm'] for p in get('math')]==['active','zero'] and max(p['err'] for p in get('math'))<1e-4
    cfg,_=profile()
    parts=one('parts')
    same(parts,warm[3],'inputs fresh')
    assert parts['config']==cfg and parts['arena']==125411328
    assert parts['host']==parts['selected']==SIZE
    assert parts['bytes']==SIZE+125411328+8192*8+512*24
    assert parts['bytes']+max(x['page']['uniformBytes'] for x in data if 'page' in x)<=7962624000
    assert [p['phase'] for p in get('inspected')]==['begin','end']
    for row in get('inspected'):
        assert row['digest']==parts['sha'] and row['bytes']==SIZE and row['scratch']==32*2**20
    imm=one('immutable')
    assert imm['host']==parts['sha'] and imm['profile']==cfg['digest']
    assert imm['packet']==digest(ST14/'task_packets/rank1.bin')
    assert imm['fresh']==digest(RAW/'breadth01_attention1.bin')
    assert one('load')['end']==warm[4]['end']
    qs=get('query')
    assert len(qs)==64
    for x,y in zip(qs,get('query',None,warm),strict=True):
        same(x,y,'case kind arm prompt greedy choices logits length count')
        rows(x['page'],x['length'],0)
    for x in data:
        if 'page' in x:
            assert x['calls']%48==0 and x['calls']==x['page']['prompt']+x['page']['tail']
            assert x['hits']=={'fresh':48,'timed':36}.get(x['arm'],0)*(x['calls']//48)
    for a in ARMS:
        u=one('prefix',a)
        same(u,one('prefix',a,warm),'p source digest reference history size meta')
        assert one('closed',a)['digest']==u['digest']
        rows(u['page'],u['p'],0)
        if a!='shots':
            ons=get('bound',a)
            assert len(ons)==len(get('unbound',a))==(7 if sample else 36)
            assert all(x['buffers']==48512 and x['digest']==imm['fresh' if a=='fresh' else 'packet'] for x in ons)
    ordered=[(q['round'],q['index'],q['order'],q['arm']) for q in get('serve')]
    assert ordered==list(sequence(sample))
    for u in get('serve')+get('comparison'):
        a=u['arm']
        w=find(warm,a,u['index'],u['round'])
        same(u,w,'length case n entry prompt')
        assert u['n']+one('prefix',a)['p']==u['length']
        assert 1<=u['count']<=96 and u['wall']>u['first']>=u['restore']+u['bind']>0
        assert sum(u['other'])>=0 and len(u['other'])==2
        assert abs(u['wall']-u['first']-u['tail']-u['cleanup'])<1e-4
        assert abs(u['wall']-sum(u[k] for k in ('bind','restore','generate','cleanup')))<1e-4
        rows(u['pre'],u['n'],0)
        if u['event']=='serve':
            assert u['treatment']=='fast'
            rows(u['page'],u['n'],u['count']-1)
            same(u['pre'],u['page'],'inputs order idsToHost idsToDevice moved upload groups miss')
            if u['round']:
                other=find(data,a,u['index'],0)
                same(u,other,'logits choices count ended prompt entry')
                same(u['page'],other['page'],'order upload moved miss resident totalRoutes')
        else:
            rows(u['page'],u['n']+u['count']-1,0)
            if u['treatment']=='original':
                same(u,w,'logits choices count ended')
            else:
                assert u['treatment']=='reference'
                same(u,find(data,a,0,0),'logits choices count ended')
                same(u['pre'],u['page'],'moved upload miss')
    assert len(get('comparison'))==(6 if sample else 0)
    print('# Serving a full prompt with half the experts on each side')
    print(f"\nCalibration {cfg['calibration']}. Active expert bytes per side {SIZE:,}. Staging {parts['arena']:,} B.")
    print(f"Peak tracked GPU buffers {data[-1]['peak']:,} B. Largest sampled process RSS {max(x.get('rss',0) for x in data):,} B.")
    print(f"Load through pipeline creation {one('load')['ms']/1000:.3f} s including the first expert audit. Both audits together {sum(q['elapsed'] for q in get('inspected'))/1000:.3f} s.")
    print('\nAll 64 factual traces and the three restored prefix histories matched their respective references.')
    if sample:
        for a in ARMS:
            assert sorted(x['treatment'] for x in get('comparison',a))==['original','reference']
        print('Three unmodified continuations matched the original full traces. All three restricted GPU continuations matched the separate masked router including every logit. No speed decision.')
        return
    labels={a:h for t,a,h in map(str.split,(path/'decoded').read_text().splitlines()) if t=='decoded'}
    assert set(labels)==set(ARMS)
    print('\n| Method | Native /16 | Changed texts vs full | Output tokens | Upload GB | GB at six | Saving % | Saving per tail input % | Route IDs MB | Post-first upload B |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    acceptable=True
    def mean_panel(a,f,src=data):
        return sum(f(x) for x in get('serve',a,src))/2
    for a in ARMS:
        grade=read(RAW/f'{label}_{a}.score.json')
        ref=read(RAW/f'warm01_{a}.score.json')
        assert grade['sha256']=={**ref['sha256'],'predictions':labels[a]}
        assert set(grade['items'])==set(ref['items']) and len(grade['items'])==16
        texts=passed=0
        for x in get('serve',a)[:16]:
            q=grade['items'][x['case']]
            r=ref['items'][x['case']]
            assert q['sha_prompt']==r['sha_prompt'] and q['tokens']==x['count'] and q['ended']==x['ended']
            passed+=int(q['pass_native'])
            texts+=int(q['sha_text']!=r['sha_text'])
        assert passed==grade['totals']['pass_native']
        upload=mean_panel(a,lambda x:x['page']['upload'])
        old=mean_panel(a,lambda x:x['page']['upload'],narrow)
        ids=mean_panel(a,lambda x:x['page']['idsToDevice']+x['page']['idsToHost'])
        cost=mean_panel(a,lambda x:x['count'])
        saving=100*(1-upload/old)
        earlier=mean_panel(a,lambda x:x['count'],narrow)
        per_tail=100*(1-(upload/(cost-16))/(old/(earlier-16)))
        acceptable &= passed==16 and min(saving,per_tail)>=20
        print(f'| {a} | {passed} | {texts} | {cost:.0f} | {upload/1e9:.3f} | {old/1e9:.3f} | {saving:.2f} | {per_tail:.2f} | {ids/1e6:.3f} | 0 |')
    print('\n| Method | Wall s per 16 | Six s per 16 | Median / p90 / worst ms | First ms | Tail ms | Peer ms |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for a in ARMS:
        times=sorted(x['wall'] for x in get('serve',a))
        old=mean_panel(a,lambda x:x['wall'],narrow)
        first=mean_panel(a,lambda x:x['first'])/16
        tail=mean_panel(a,lambda x:x['tail'])/16
        total=sum(sum(x['other']) for x in get('serve',a))/1e6
        print(f'| {a} | {sum(times)/2000:.3f} | {old/1000:.3f} | {median(times):.2f} / {times[28]:.2f} / {times[31]:.2f} | {first:.2f} | {tail:.2f} | {total:.3f} |')
    print('\nDifferent sessions. Totals count 16 requests averaged across two orders. No inference on speed.')
    print('Shared bank passes the quality and 20% traffic screen.' if acceptable else 'Stop this bank under the shared traffic rule.')


if __name__=='__main__':
    report(sys.argv[1])
