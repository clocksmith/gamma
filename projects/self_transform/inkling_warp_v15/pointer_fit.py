"""Fit on current-turn rows. A separate ordinary prompt supplies a KL control per batch."""
from pathlib import Path
import sys
from time import perf_counter as now
import math
import torch as t
from mask import check,sha,emit,runtime,attach,Resident
from common import raw
from call_language import Language,END
from call_head import bucket,objective,decoder
from desk_serve import INPUTS,load,predict
from calls import orders
from desks import DESKS,key,USER,END as STOP_TEXT,MODEL
from pointer_pairs import contrast
from pointer_code import Fit,unpack,KINDS
from pointer_bind import enabled,scatter
from smallfit import ceiling

SEED=151958
PAIRS='98f15364c9df1fb1d85b4adfc73f635021464543c01386a13a56113fa6c86066'
ANCHORS=[
    'Write a friendly line inviting my neighbors to a picnic.',
    'Explain in five words how a sundial works.',
    'What is the sum of three and five?',
    'Turn the word table into a plural noun.',
    'Name a color between yellow and red.',
    'Finish the sentence. The cat sat on the',
    'Translate good evening into French.',
    'Which is heavier, a truck or a feather?',
    'Give one word with the opposite meaning of north.',
    'What do a compass and a map help you do?',
    'Write the next digit after four.',
    'Which month follows March?',
]


def anchors(s,language):
    rows=[]
    for j,text in enumerate(ANCHORS):
        ids=list(language.tokens(USER+text+STOP_TEXT+MODEL))
        # Single zero-length answer. No token enters the anchor input.
        rows.append(dict(case='reference'+str(j),ids=ids,goal=[END]))
    ref=s.serve.full([r['ids'] for r in rows])
    logits,index=t.topk(ref,128,dim=1)
    emit(event='anchors',source=key(rows),reference=sha(raw(ref.contiguous())),bytes=index.nbytes+logits.nbytes)
    return [(q,idx,z.softmax(0)) for q,idx,z in zip(rows,index,logits,strict=True)]


def evaluate(s,lang,kind,program,task,b,control,fit=None):
    from target_loss import trace
    from backprop import features
    m=s.model
    training=fit is not None
    rows=b+([control[0]] if training else [])
    if training:fit.opt.zero_grad(set_to_none=True)
    tree,y,n=trace(rows)
    indices=[]
    offset=0
    for row in rows:
        offset+=len(row['goal'])
        indices.append(tree.ends[offset-1])
    mask=scatter(tree,rows,indices)
    head=m.d['lm_head.weight']
    s.serve.api.guard(32)
    with enabled(s,kind,program,mask) as counts:
        s.serve.set([],False)
        try:
            with t.set_grad_enabled(training):
                h=features(m,tree)
                check(len(h)==n and counts['forwards']==1,'hidden')
                if training:
                    _,idx,prob=control
                    old=h[-1]@head[idx].float().T
                    pred=30*t.tanh(old/30)
                    anchor=t.nn.functional.kl_div(pred.log_softmax(0),prob,reduction='sum')
                    h=h[:-1]
                    y=y[:-1]
                else:anchor=t.tensor(0.)
                data=bucket(lang,task,b,h,y)
                loss,k,num,vc,nv=objective(data,None,head,5 if training else 1)
                energy=loss+.1*anchor
            if training:
                energy.backward()
                gradient=fit.update()
            else:gradient=0.
        finally:s.serve.clear()
    check(counts['earlier_rows']>0 and math.isfinite(float(energy.detach())),'finite')
    return dict(loss=float(loss.detach()),hits=k,n=num,values=vc,copy=nv,kl=float(anchor.detach()),
                grad=gradient,**counts)


def validation(s,lang,kind,program,domain,val):
    totals=dict(n=0,hits=0,copy=0,values=0)
    acc=0.
    for b in val:
        stats=evaluate(s,lang,kind,program,domain[b[0]['case']],b,None)
        for k in totals:totals[k]+=stats[k]
        acc+=stats['loss']*stats['n']
    check(totals['n']==422 and totals['copy']==143,'validation')
    return dict(**totals,loss=acc/totals['n'])


def train(s,lang,kind,tasks,start):
    buckets,val=orders(tasks)
    domain={r['case']:d for d,k in tasks.items() for r in k['fit']+k['val']['catalog']}
    alternate=contrast(lang,tasks)
    check(key(alternate)==PAIRS,'contrast')
    second=[[alternate[r['case']] for r in b] for b in buckets]
    emit(event='data',arm=kind,schema=sha(lang.schema),inputs=INPUTS,first=key(buckets),
         second=key(second),validation=key(val),pairs=PAIRS,seed=SEED)
    ordinary=anchors(s,lang)
    fit=Fit(s,lang.schema,kind,SEED)
    empty=fit.bytes()
    with enabled(s,kind,unpack(kind,lang.schema,empty)):
        check(t.equal(s.probe(),s.ref),'identity')
    emit(event='identity',packet=sha(empty),bytes=len(empty))
    best=None
    for j,b in enumerate(buckets+second,1):
        before=now()
        blob=fit.bytes()
        live=fit.use(blob)
        stats=evaluate(s,lang,kind,live,domain[b[0]['case']],b,ordinary[(j-1)%len(ordinary)],fit)
        emit(event='update',step=j,packet=sha(blob),seconds=now()-before,peak_kib=ceiling(),**stats)
        check(now()-start<105*60,'fit time')
        if j not in (64,128):continue
        before=now()
        b=fit.bytes()
        values=validation(s,lang,kind,unpack(kind,lang.schema,b),domain,val)
        emit(event='candidate',step=j,packet=sha(b),seconds=now()-before,**values)
        trial=(values['loss'],j,b)
        if best is None or trial<best:best=trial
    return best


def main(kind,source,out):
    runtime('st15_current_'+kind,'desks.json:fit,val-catalog,dev-catalog,retain')
    start=now()
    tasks=load(source)
    s=Resident(attach())
    language=Language(s.tok,tasks)
    loss,step,blob=train(s,language,kind,tasks,start)
    path=out/(kind+'.bin')
    with path.open('xb') as f:f.write(blob)
    check(path.read_bytes()==blob,'packet')
    emit(event='selected',packet=sha(blob),loss=loss,step=step,bytes=len(blob),seconds=now()-start)
    s.verify('training',full=True)
    for d in DESKS:
        arm=d+'_'+kind
        before=now()
        data=unpack(kind,language.schema,path.read_bytes())
        with decoder(s,language,d,None),enabled(s,kind,data,wrapped=True) as counts:
            pairs,scale=data
            n=scale.nbytes+sum(u.nbytes+v.nbytes for u,v in pairs)
            emit(event='attached',arm=arm,packet=sha(blob),bytes=n,seconds=now()-before)
            emit(event='active',arm=arm,**s.facts())
            predict(s,tasks[d]['dev']['catalog'],arm,out)
            done=now()
        del pairs,scale,data
        cleared=now()
        s.verify(arm,full=True)
        emit(event='closed',arm=arm,undo_s=cleared-done,verify_s=now()-cleared,**counts)
        check(now()-start<132*60,'wall time')
    emit(event='complete',seconds=now()-start,peak_kib=ceiling())


if __name__=='__main__':
    main(sys.argv[1],*[Path(x).resolve() for x in sys.argv[2:]])
