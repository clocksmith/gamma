"""End-to-end synthetic exercise of capture, optimizer, validation and trace verifier."""
from contextlib import chdir
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace
import tempfile,json
import torch as t

from smoke_fit import generate
import train_five as u
import trace_check as checker
import window as w

def case(api,writer,full,k):
    path=full.paths
    def margins(m,active):
        if getattr(m,'_read_last',False):
            m._local_state=(full.key,full.residual,full.states)
        return full.scores(api,m,active[0][23] if active else None)
    path.margins=margins
    records=[{'id':f'x-{k}-{i}','gold':'NO' if i%2 else 'YES'} for i in range(len(path.ends))]
    return records,path

@t.no_grad()
def main():
    t.manual_seed(642415)
    t.set_num_threads(2)
    api,writer,batch=generate()
    training=[case(api,writer,x,n) for n,x in enumerate(batch[0])]
    # Restrict the validation and unrelated sets to the specified dimensions.
    dev=[]
    for n,x in enumerate(batch[0]):
        x=w.Full(__import__('smoke_fit').Record(8),x.key[:56],x.residual[:56],tuple(v[:56] for v in x.states))
        dev.append(case(api,writer,x,10+n))
    unrelated=dev[:2]
    g=u.GROUPS[0]
    records={g:{'fit':u.flatten(training)}}
    initial=u.decide(writer.live.m,dev)
    lines=[dict(arm='q16',group=g,id=r['id'],margin=m) for r,m in zip(u.flatten(dev),initial,strict=True)]
    with tempfile.TemporaryDirectory() as tmp, chdir(tmp),patch.object(checker,'BASE',list(writer.base)):
        dest=Path('runs')/g
        dest.mkdir(parents=True)
        (dest.parent/(g+'.trace.jsonl')).touch()
        Path('controls.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in lines))
        with (dest.parent/(g+'.trace.jsonl')).open('w') as f:
            def emit(event,**fields):
                print(json.dumps(dict(event=event,rss_kib=1,**fields),allow_nan=False),file=f)
            emit('loaded',threads=6)
            m=writer.live.m
            units,amplitude=u.signed(writer)
            emit('start',group=g,order=u.ALL,codes=writer.base,compute=writer.views,
                 amplitude=u.p.digest(u.p.raw(units)),amplitude_bytes=4608,head_bytes=9216,
                 expected=int(units.count_nonzero())*u.p.W,movement=float(amplitude.double().norm())*u.p.W**.5,
                 norm=float(m.layers[23][u.WEIGHT].double().norm()))
            cache=w.capture(api,m,training,emit)
            with (dest/'fit.jsonl').open('x') as fp:
                def trace(event,**fields):
                    if event=='endpoint':
                        u.save(fp,g,fields['arm'],'fit',u.flatten(training),fields['scores'])
                    emit(event,**fields)
                manifest={a:u.fit(api,writer,cache,a,dest,trace) for a in u.ALL}
            (dest/'locked.json').write_text(json.dumps(manifest))
            emit('locked',sha=checker.sha(dest/'locked.json'),seconds=100.)
            with (dest/'results.jsonl').open('x') as fp:
                u.evaluate(g,writer,dev,unrelated,dest,manifest,fp,emit,u.ALL)
            emit('done',group=g,seconds=200.)
        report=checker.trace(dest.parent,g,records)
        print('Five synthetic training and evaluation paths passed. Relative gradient error',report['gradient'])
        # A changed factor must be rejected even if all recorded output metrics agree.
        bad=dest/'coupling.bin'
        bad.write_bytes(bad.read_bytes()[::-1])
        try:checker.trace(dest.parent,g,records)
        except AssertionError:pass
        else:raise RuntimeError('accepted corrupted sign program')

if __name__=='__main__':main()
