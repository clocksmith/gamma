"""Static next-turn evaluation. No tool executor. Keep only token digests and decision evidence."""
import gc,sys,time,json
from pathlib import Path
import torch as t
import peft_session as ps
import measure as teacher
import public_data
from incremental import Cache,wire
from read_cases import panel,inputs,pin,need
from redact import tags,criteria,DONE

NOW=time.perf_counter
OUT=Path('episode')


def event(kind,**kw):
    print(json.dumps(dict(kind=kind,rss_kib=ps.peak(),**kw),allow_nan=False),flush=True)


def forward(m,ids,tail=True):
    from run import model
    model.guard(32)
    m.attention.count.clear()
    m.active=[]
    m.dist=t.empty((len(ids),0))
    m.conv=m.history.conv
    hid=m.hidden(ids)
    m.history.verify()
    info=m.attention.verify()
    need(info['active']==(240 if m.attention.overlay else 0),'teacher uses')
    z=m.logits(hid[-1:] if tail else hid).contiguous()
    need(z.shape[1]==200058 and bool(t.isfinite(z).all()),'logits')
    return z


def simple(m,cls,seqs,arm):
    from run import Paths
    m.__class__=cls
    values,stats=ps.evaluate(m,Paths(seqs),overlay=m.attention.overlay,gain=1.)
    # ps.evaluate clears overlay by design. Caller must rebind after this check.
    event('ordinary',arm=arm,sha=stats['sha'],overlaid=stats['active'] if 'active' in stats else 0)
    return values,stats


def qualify(m,regular,increment,seqs,overlay,arm):
    begin=NOW()
    m.__class__=regular
    from run import Paths
    direct=[]
    for n in range(3,-1,-1):
        tree=Paths([v[:len(v)-n] for v in seqs])
        m.active=[]
        m.attention.overlay=overlay
        m.attention.count.clear()
        m.attention.gain=1.
        m.conv=tree.conv
        m.dist=tree.dist
        z=m.logits(m.hidden(tree.ids)[tree.ends])
        need(m.attention.verify()['active']==(240 if overlay else 0),'comparison taps')
        direct.append(z)
    m.__class__=increment
    m.attention.overlay=overlay
    m.attention.gain=1.
    m.history=Cache(len(seqs),max(map(len,seqs)))
    for j,v in enumerate(seqs):
        m.history.prefill(j,len(v)-4)
        forward(m,v[:-4])
    checks=[]
    for k,ref in enumerate(direct):
        m.history.step(list(range(len(seqs))))
        z=forward(m,[v[k-4] for v in seqs],False)
        checks.append(dict(step=k,full=ref.argmax(1).tolist(),fast=z.argmax(1).tolist(),
                           error=(ref-z).abs().amax(1).tolist()))
    del m.history
    result=dict(checks=checks,elapsed=NOW()-begin,arm=arm)
    ps.record(OUT/(arm+'-cache.json'),result)
    event('cache',arm=arm,error=max(max(v['error']) for v in checks),
          changes=sum(a!=b for v in checks for a,b in zip(v['full'],v['fast'])))
    need(all(tup['full']==tup['fast'] and max(tup['error'])<=.25 for tup in checks),'cache discrepancy')


def turns(m,ids,meta,docs,tok,arm):
    eos=tok.encode(DONE,add_special_tokens=False).ids
    need(len(eos)==1,'stop encoding')
    # Fixed packing order, by length only. Leave enough room for the next turn.
    roster=sorted([k for k,v in meta.items() if v['turn']>0],key=lambda k:(len(ids[k]),k))
    failed=[k for k in ids if not meta[k]['turn']]
    need(len(failed)==1 and len(roster)==21,'budget roster')
    data={k:dict(n=0,ended=False,digest=pin([]),result=tags('',docs[k],False)) for k in failed}
    m.__class__=wire(__import__('model'))
    for no in range(0,len(roster),7):
        batch=roster[no:no+7]
        prefix=NOW()
        m.history=Cache(len(batch),max(meta[k]['length']+meta[k]['turn'] for k in batch))
        generated=[[] for _ in batch]
        for j,k in enumerate(batch):
            m.history.prefill(j,len(ids[k]))
            logits=forward(m,ids[k])
            generated[j].append(int(logits[0].argmax()))
            event('prefill',arm=arm,history=k,positions=len(ids[k]),elapsed=NOW()-prefix)
        start=NOW()
        size=m.history.bytes()
        ticks=1
        while True:
            active=[j for j,k in enumerate(batch) if generated[j][-1]!=eos[0] and len(generated[j])<meta[k]['turn']]
            if not active:break
            m.history.step(active)
            z=forward(m,[generated[j][-1] for j in active],False)
            for j,next_id in zip(active,z.argmax(1).tolist(),strict=True):generated[j].append(next_id)
            ticks+=1
            if ticks%32==0:event('advance',arm=arm,part=no,tick=ticks,lanes=len(active),elapsed=NOW()-start)
        stop=NOW()
        for k,seq in zip(batch,generated,strict=True):
            ended=seq[-1]==eos[0]
            # Do not print, store or execute generated text.
            text=tok.decode(seq,skip_special_tokens=False) if ended else ''
            data[k]=dict(n=len(seq),ended=ended,digest=pin(seq),result=tags(text,docs[k],ended))
        rec=dict(keys=batch,prefix_s=start-prefix,decode_s=stop-start,cache_bytes=size,
                 tokens=sum(map(len,generated)),ticks=ticks,outputs={k:data[k] for k in batch})
        ps.record(OUT/f'{arm}-{no//7}.json',rec)
        event('batch',arm=arm,part=no,tokens=rec['tokens'],seconds=rec['decode_s'],cache_bytes=size)
        del m.history
        gc.collect()
    need(set(data)==set(docs),'missing history')
    ps.record(OUT/(arm+'-scores.json'),data)


def main():
    need(sys.argv[1:]==['--public-factors'],'explicit release')
    from run import initialize,model,root,tokenizer
    records=public_data.roster()
    info,row=records[5]
    ids,meta=panel('public',root/'tokenizer.json')
    need(json.loads(Path('selected.json').read_bytes())==meta,'wrong histories')
    docs={r['id']:r for r in inputs('public/antiloop.txt')}
    checks={k:criteria(v) for k,v in docs.items()}
    need(json.loads(Path('judgekeys.json').read_bytes())==checks,'wrong criteria')
    frozen=[r[2] for r in teacher.keep(tokenizer)]
    shapes=public_data.sites(row)
    need(len(shapes)==120 and row['alpha']/row['rank']==1,'release')
    start=NOW()
    m=initialize()
    m.attention=teacher.Products(m,shapes)
    digest=m.attention.anchor()
    regular=ps.install(model)
    inc=wire(model)
    m.attention.overlay={}
    files={}
    for arm in ('base','loop'):
        if arm=='loop':
            fac,files=public_data.read_public(info,row,json.loads((root/'manifest.json').read_bytes())['tensors'])
        else:fac={}
        m.attention.overlay=fac
        _,retention=simple(m,regular,frozen,arm)
        ps.record(OUT/(arm+'-ordinary.json'),retention)
        qualify(m,regular,inc,frozen[:4],fac,arm)
        turns(m,ids,meta,docs,tokenizer,arm)
        m.attention.overlay={}
        del fac
        need(digest==m.attention.anchor(),'weight hash')
        gc.collect()
    _,end=simple(m,regular,frozen,'replay')
    need(json.loads((OUT/'base-ordinary.json').read_bytes())['sha']==end['sha'],'base replay')
    ps.record(OUT/'exit.json',dict(anchor=digest,files=files,end=end,peak_kib=ps.peak(),
                                    total_s=NOW()-start,threads=t.get_num_threads()))
    event('done',s=NOW()-start)


if __name__=='__main__':main()
