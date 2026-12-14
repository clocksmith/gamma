"""Numerical observers. These tensors must be released before live installation."""
from contextlib import contextmanager
import numpy as np
import torch as t
import hashlib
import expect as ex
import backprop as bp
from program12 import require as need
from enumerate_codes import G

LABELS=('s23','fine','ordered','reverse')
VIRTUAL=('target','s16','s9')
STEPS=(11,17,23,29,35,41,47)


def sha(array):
    if isinstance(array,t.Tensor):array=array.detach().contiguous().numpy()
    return hashlib.sha256(memoryview(array).cast('B')).hexdigest()


@contextmanager
def tap(call,alternate=None,record=None):
    """Collect seven real gated vectors, or serve a separate reference."""
    need(not call.overlays and call.taps is None and 'read' not in vars(call),'shared calls')
    plain=call.read
    def tracked(x,i,name):
        if name==bp.O and i in bp.SITES:
            if record is not None:record.append((i,x.detach().clone()))
            if alternate is not None:
                call.calls.append(i)
                return x@alternate[i].T
        return plain(x,i,name)
    call.read=tracked
    try:yield
    finally:del call.read


def intended(raw,arm,site):
    """Exact intended change in deployment units and prior excluded positions."""
    change=np.zeros(raw.shape,dtype='f8')
    dropped=np.zeros(raw.shape,dtype=bool)
    for lo in range(0,len(raw),48):
        block=raw[lo:lo+48]
        center,_,ok=ex.split(block,0)
        sl=slice(lo,lo+len(block))
        if arm=='A':
            need(len(site)==1 and site[0].axis==0 and site[0].mode==3,'sibling')
            before=center.copy()
            ex.group(center,np.ones(center.shape,bool),site[0],lo)
            change[sl]=(center-before)/G
            a,b=ex.columns(0)
            missing=~(ok[:,a]&ok[:,b])
            dropped[sl,a]=missing
            dropped[sl,b]=missing
        else:
            need(arm=='Q' and not site[0],'Q2')
            change[sl]=ex.product(site,lo,len(block))/G
            dropped[sl]=~ok
    return change,dropped


def materialize(raw,change,arm,site,label):
    """Immutable reference only. The writer reconstructs all real images separately."""
    if label in VIRTUAL:
        if label=='target':inc=change
        else:
            scale=1<<int(label[1:])
            inc=ex.nearest(change*scale)/scale
        return (raw.astype('f8')+inc).astype('f4')
    mode=LABELS.index(label)
    dest=np.empty_like(raw)
    for lo in range(0,len(raw),48):
        x=raw[lo:lo+48]
        q,r,ok=ex.split(x,mode)
        if arm=='A':ex.group(q,ok,site[0],lo)
        else:ex.elemental(q,ok,site,lo)
        dest[lo:lo+len(x)]=ex.assemble(q,r,ok,x,mode)
    return dest


def stats(err):
    d=err.double()
    need(bool(t.isfinite(d).all()),'nonfinite')
    return dict(n=d.numel(),ss=float(t.sum(d.square())),peak=float(d.abs().max()))


def project(raw,data,arm,site,prior):
    """Return only metrics and three perturbed FP32 controls. No base copies."""
    change,dropped=intended(raw,arm,site)
    keep=~dropped
    old=materialize(raw,change,arm,site,'s23')
    orig=t.from_numpy(raw)
    exact=orig.double()+t.from_numpy(change)
    answers={step:x.double()@exact.T for step,x in data}
    energy={step:stats(x.double()@t.from_numpy(change).T) for step,x in data}
    tables={}
    controls={}
    for label in (*VIRTUAL,*LABELS):
        out=old if label=='s23' else materialize(raw,change,arm,site,label)
        if label in VIRTUAL:controls[label]=t.from_numpy(out)
        h=sha(out)
        delta=out.astype('f8')-raw
        error=delta-change
        if label in LABELS and prior is not None:
            known=prior[LABELS.index(label)]
            need(known['digest']==h,'matrix receipt')
            need(abs(known['loss']-float(np.sum(error**2))*G**2)<=1e-7*max(1,known['loss']),'target')
        # Partition by the original eligibility mask, including disabled partners.
        dense=t.from_numpy(error)
        masked=t.from_numpy(np.where(dropped,error,0.))
        measures={}
        for step,x in data:
            only=x.double()@masked.T
            all_err=x.double()@dense.T
            y=x@t.from_numpy(out).T
            measures[step]=dict(old_eligible=stats(all_err-only),old_excluded=stats(only),
                matrix=stats(all_err),product=stats(y.double()-answers[step]),y_sha=sha(y))
        mod=out.view('u4')!=old.view('u4')
        tables[label]=dict(digest=h,altered_on_old=int((mod&keep).sum()),
            altered_on_excluded=int((mod&dropped).sum()),weight=stats(dense),calls=measures)
    result=dict(prior_excluded=int(dropped.sum()),input=[dict(step=k,shape=list(x.shape),sha=sha(x),
                displacement=energy[k]) for k,x in data],methods=tables)
    return result,controls


def observe(arrays,inputs,arm,packets,known=None):
    need(tuple(i for i,x in inputs)==bp.TRACE,'all seven sites')
    control={lab:{} for lab in VIRTUAL}
    results={}
    plan=ex.spec(arm,packets)
    for i in bp.SITES:
        calls=[(step,x) for step,(j,x) in zip(STEPS,inputs,strict=True) if i==j]
        prior=None if known is None else [q['singles'][arm]['stats'][str(i)] for q in known]
        results[i],temp=project(arrays[i],calls,arm,plan[i],prior)
        for k in control:control[k][i]=temp[k]
    return results,control


def certify(arrays,inputs,summary,label):
    """Repeat the product on the installed memory, including each recurrent call."""
    for i,a in arrays.items():
        need(sha(a)==summary[i]['methods'][label]['digest'],'live word mismatch')
    out=[]
    for step,(i,x) in zip(STEPS,inputs,strict=True):
        digest=sha(x@t.from_numpy(arrays[i]).T)
        need(digest==summary[i]['methods'][label]['calls'][step]['y_sha'],'live multiply')
        out.append(digest)
    return out
