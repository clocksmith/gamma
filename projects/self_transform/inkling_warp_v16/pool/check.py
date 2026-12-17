"""Rebuild the score matrix in explicit feature space. Uses no final labels."""
import json
import sys
import base64
from pathlib import Path
from time import perf_counter_ns
import resource
import numpy as np
from predict import read, save, digest, order, Reader, unit, INPUT


def design(rows,col,removed,reverse):
    # Reverse training order, use an explicit common and job-specific feature block.
    take=[r for r in rows[:320] if r['job']!=removed]
    if reverse:
        take.reverse()
    tests=rows[320:]
    allrows=take+tests
    labels=sorted(set(r['job'] for r in rows))
    idx=np.array([labels.index(r['job']) for r in allrows])
    Y=np.array([float(r['label'][col])*2-1 for r in take])
    n=len(Y)
    G=np.array([r['fields'][col]['gap'] for r in allrows])
    G[:n]=G[:n].astype('<f4')
    P=2/(1+np.exp(-2*G/3))-1
    a=np.array([np.frombuffer(base64.b64decode(r['fields'][col]['bytes']),dtype=np.int8)
                for r in allrows],dtype='d')
    a/=np.sqrt((a*a).sum(1))[:,None]
    for j in range(20):
        t=(idx[:n]==j)
        if not t.any():
            a[idx==j]=0
            continue
        a[idx==j]-=a[:n][t].mean(0)
        a[idx==j]/=np.sqrt(max(.015,float((a[:n][t]**2).sum(1).mean())))
    augmented=np.column_stack((np.ones(len(P)),P,a))
    return augmented,idx,Y,n,P


def independent(rows,c,removed=None,reverse=True,full=True):
    a,idx,Y,n,P=design(rows,c,removed,reverse)
    observed=[]
    choices=('local','joint','all','confidence') if full else ('joint',)
    for m in choices:
        left=a if m!='confidence' else a[:,:2]
        shared=m!='local'
        private=m!='all'
        # Form the two sufficient dot products independently by blocks.
        if shared:
            base=left@left[:n].T
        else:
            base=np.zeros((len(left),n))
        if private:
            for j in range(20):
                q=idx==j
                r=q[:n]
                if r.any():
                    base[np.ix_(q,r)]+=left[q]@left[:n][r].T
        base/=int(shared)+int(private)
        chol=np.linalg.cholesky(base[:n]+2*np.eye(n))
        weights=np.linalg.solve(chol.T,np.linalg.solve(chol,Y-P[:n]))
        observed.append(P[n:]+base[n:]@weights)
    return np.array(observed).T


def verify(rows,report):
    assert report['derived']==INPUT
    ids=order()[320:]
    joint={}
    checks=[]
    for c in (1,0):
        saved=np.array([report['raw'][k][c] for _,_,k in ids])
        check=independent(rows,c)
        delta=float(np.max(np.abs(saved-check)))
        assert delta<1e-9 and np.array_equal(saved>0,check>0)
        checks.append(delta)
        # Delete one job from an active catalog and compare with learning without it.
        entries=Reader()
        for r in rows[:320]:
            a=r['fields'][c]
            entries.append(r['job'],unit(a['bytes']),a['gap'],int(r['label'][c]))
        recovered=independent(rows,c,reverse=False,full=False)[:,0]
        for name in sorted(set(x[1] for x in ids)):
            sliced=entries.without(name)
            assert len(sliced.ids)==304 and name not in sliced.ids
            absent=independent(rows,c,name,full=False)[:,0]
            other=np.array([j!=name for _,j,k in ids])
            j=int(np.flatnonzero(other)[0])
            t=rows[320+j]['fields'][c]
            actual=sliced.ask(ids[j][1],unit(t['bytes']),t['gap'])[1]
            assert abs(actual-absent[j])<1e-9
            joint.setdefault(name,[]).append([int(x) for x in np.flatnonzero(other&((absent>0)!=(saved[:,1]>0)))])
            # Reinsert in chronological order from the same approved files, no refitting labels.
            it=iter(zip(sliced.ids,sliced.x,sliced.gaps,sliced.labels))
            restored=Reader()
            for slot,job in enumerate(entries.ids):
                if job==name:
                    x,g,y=entries.x[slot],entries.gaps[slot],entries.labels[slot]
                else:
                    check_id,x,g,y=next(it)
                    assert check_id==job
                restored.append(job,x,g,int(y>0))
            assert restored.ids==entries.ids and restored.gaps==entries.gaps and restored.labels==entries.labels
            assert np.array_equal(restored.x,entries.x)
            assert next(it,None) is None
        # All restored catalogs are byte identical. Evaluate the complete one once.
        for j,r in enumerate(rows[320:]):
            t=r['fields'][c]
            value=restored.ask(r['job'],unit(t['bytes']),t['gap'])[1]
            assert value==saved[j,1] and abs(value-recovered[j])<1e-9
    changed={j:len(set(l+r)) for j,(l,r) in joint.items()}
    return dict(worst=max(checks),skill_count=len(changed),survivors=20*152,
                changed_after_removal=changed,changed=sum(changed.values()),restored_votes=320)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('enable assertions')
    file,guess,dst=map(Path,sys.argv[1:])
    t=perf_counter_ns()
    audit=verify(read(file),json.loads(guess.read_bytes()))
    audit.update(prediction_hash=digest(guess.read_bytes()),ns=perf_counter_ns()-t,
                 rss_native=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save(dst,audit)
    print(audit)
