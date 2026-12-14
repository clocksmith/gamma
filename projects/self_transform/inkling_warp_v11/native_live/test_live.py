"""Fictional output-only records for the grade, and a generated projection integration test."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib,json,sys,os
from select_live import choose
import live_grade as gr
import loop_judge as lj

def fixture():
    decl={'methods':{k:{'exact':120,'valid':True} for k in ('direct','phase16','binary16','binary64')}}
    decl['families']={str(i):dict(results={k:dict(passed=True,cost=b)
                  for k,b in zip(decl['methods'],(100,90,80,70),strict=True)}) for i in range(5)}
    assert choose(decl)==['binary64','phase16']
    decl['methods']['binary64']['exact']=119
    assert choose(decl)==['binary16','phase16']
    decl['methods']['phase16']['valid']=False
    assert not choose(decl)
    goals=lj.cases()
    x=[dict(id=k,argmax=v['action'] if v['move'] else [200004]+v['action'][1:]) for k,v in goals.items()]
    marks=dict(exact=dict(missed_progress=[]))
    facts=dict(yes=[1]*16,no=[0]*16,top=[146946]*16)
    def check(a,f=facts):return gr.compare(goals,a,x,marks,f,facts)
    assert check(x)['faithful']
    q=json.loads(json.dumps(x))
    m=next(r for r in q if r['argmax'][0]==200004)
    m['argmax'][1]+=1
    assert check(q)['faithful'] and check(q)['later']==[[m['id'],1]]
    m=next(r for r in q if r['argmax'][0]!=200004)
    m['argmax'][1]+=1
    c=check(q)
    assert not c['faithful'] and not c['first'] and c['exact']==[m['id']]
    assert not check(x,dict(facts,top=[1]*16))['faithful']
    assert not check(x,dict(facts,no=[3]*16))['faithful']
    print('Selection, action and scoring edge cases verified.')

def process():
    # Two nonadjacent, full-sized generated projection matrices in one RAM region.
    import numpy as np
    import joint as j,storage as st,runtime
    import live_inverse as iv, live_storage as ls
    from test_storage import example,independent_table
    path=Path('learned/generators.bin')
    pin=j.digest(path.read_bytes()).hex()
    config=st.configuration(path,pin)
    table=independent_table()
    sites=[0,4]
    with ls.resident(sites) as seg:
        params={};pins=[]
        arm='phase16'
        for i,w in iv.regions(seg,sites):
            x,f,_=example(w.shape,34569+i)
            w[:]=x
            params[i]=ls.from_bytes(f,w.shape)
            del x
            q=st.audit(w,f,i,table)
            p=dict(site=i,name=str(i),shape=list(w.shape),base=q['initial'],
                   ordinary=q['target'],casts=q['casts'],adapter=q['adapter'])
            p[arm]=st.install(w,f,i,arm,config,q,table)['active']
            assert st.restore(w,i,config)[0]==f
            pins.append(p)
            del f,w
        pairs=[(w,params[i]) for i,w in iv.regions(seg,sites)]
        first=runtime.stamp(pairs)
        active,stream,_=runtime.write(pairs,first,[p['ordinary'] for p in pins],'external')
        end,rest,_=runtime.write(pairs,active,[p['base'] for p in pins],'external',True,stream,
                                 [p['adapter'] for p in pins])
        assert first==end and rest is None
        del pairs,stream
        b=ls.verify(seg,sites,pins,'base',params)
        bad=pins[:-1]+[dict(pins[-1],phase16='0'*64)]
        try:ls.install(seg,sites,bad,params,config,table,arm)
        except ValueError as e:assert str(e)=='cross-machine bytes'
        else:raise AssertionError('mismatched active pin')
        assert b==ls.verify(seg,sites,pins,'base',params)
        report=ls.install(seg,sites,pins,params,config,table,arm)
        assert not params and report['base']==b
        for _,w in iv.regions(seg,sites):pass
        w.flat[-1]^=1
        broken=hashlib.sha256(seg.buf).digest()
        try:iv.recover(seg,sites,config)
        except ValueError:pass
        else:raise AssertionError('late corruption')
        assert hashlib.sha256(seg.buf).digest()==broken
        w.flat[-1]^=1
        del w
        params,report2=ls.recover(seg,sites,pin,arm,pins)
        assert ls.verify(seg,sites,pins,'base',params)==b==report2['base'] and report2['active']==report['active']
    print('Two-site generated install, late integrity fault, export and separate reader verified.')

if __name__=='__main__':
    fixture()
    if sys.argv[1:]==['--arrays']:process()
