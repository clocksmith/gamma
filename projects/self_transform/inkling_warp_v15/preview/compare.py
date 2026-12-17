"""Keep authoring, model tasks, fitting and deterministic grading separate."""
import json
from hashlib import sha256
from pathlib import Path
import platform
import resource
import subprocess
import sys
from time import perf_counter as clock

from replay import ROOT, check, neighbors, NAMES
from adjudicate import score


def read(name):
    return json.loads((ROOT/name).read_bytes())


def save(path,data):
    path.write_text(json.dumps(data,indent=2,sort_keys=True)+'\n')


def examples():
    return read('examples.json')


def inputs():
    return read('requests.json')


def tag(cases,rows):
    assert len(cases)==len(rows)
    return {x['id']:r for x,r in zip(cases,rows,strict=True)}


def plain(path):
    t=clock()
    from checker import classify
    started=clock()
    train=examples()
    cases=inputs()
    dispatch=[]
    for x in cases+train:
        s=clock()
        prediction=classify(x['record'],x['question'],x['draft'])
        dispatch.append((prediction,(clock()-s)*1e3))
    done=clock()
    idx=neighbors(path)
    finished=clock()
    rows={'code':[z for z,ms in dispatch]}
    for which in ['one','three','five']:
        rows[which]=[z[which] for z in idx['cases']+idx['support']]
    return {'predictions':{k:tag(cases,w[:len(cases)]) for k,w in rows.items()},
            'training':{k:tag(train,w[len(cases):]) for k,w in rows.items()},
            'code_ms':[ms for z,ms in dispatch[:len(cases)]],'all_code_s':done-started,
            'import_s':started-t,'neighbor_process_s':finished-done,
            'machine':platform.machine(),'bytes':(ROOT/'checker.py').stat().st_size}


def seal(gpu,pack,cpu,out):
    calls,memos,samples,events=check(gpu,pack,'review')
    ref=json.loads(cpu.read_bytes())
    cases=inputs()
    assert ref['predictions']==plain(pack)['predictions']
    cand=dict(ref['predictions'])
    for a in NAMES:
        cand[a]=tag(cases,[calls[i,a]['answers'] for i in range(len(cases))])
    save(out,cand)
    print('Locked',sha256(out.read_bytes()).hexdigest())


def grade(path):
    labels=read('judge.json')
    assert labels==read('author.json')
    cases=inputs()
    pred=json.loads(path.read_bytes())
    return {k:score(cases,labels,x) for k,x in pred.items()}


def mixed(ordinary,compiled):
    from fit import CHECKS
    names=CHECKS
    train=examples()
    options={k:list(map(x.__getitem__,[r['id'] for r in train])) for k,x in ordinary['training'].items()}
    for mode in ('selected','concat'):
        options[mode]=[''.join('1' if compiled[mode,name]['oof'][i]>=0 else '0' for name in names) for i in range(len(train))]
    return [min(options,key=lambda k:sum(e['labels'][j]!=p[j] for e,p in zip(train,options[k],strict=True))) for j in range(4)]


def acquire(folder,source,target):
    # This function receives no development case or grading key.
    from fit import fit, CHECKS, MODES
    t=clock()
    _,_,states,_=check(folder,source,'support')
    verified=clock()
    compiled=fit(states)
    completed=clock()
    cost={}
    for method in MODES+('selected',):
        dest=target/method
        dest.mkdir()
        cost[method]={}
        for name in CHECKS:
            info=compiled[method,name]
            data=info['packet']
            (dest/(name+'.rvp')).write_bytes(data)
            cost[method][name]=dict(bytes=len(data),sha256=sha256(data).hexdigest(),
                rate=info['rate'],train_errors=info['losses'][0],train_mse=info['losses'][1])
    ended=clock()
    metadata=dict(sha256=sha256(states).hexdigest(),files=cost,review_s=verified-t,fit_s=completed-verified,
                  write_s=ended-completed,rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,platform=platform.system())
    return compiled,metadata


def predict(gpu,pack,folder,source,cpu,base,target):
    from fit import CHECKS, MODES, MODEL, unit, transform
    from fit import np
    assert target.is_dir() and not list(target.iterdir())
    controls=json.loads(base.read_bytes())
    ordinary=json.loads(cpu.read_bytes())
    compiled,info=acquire(folder,source,target)
    info['mixed']=mixed(ordinary,compiled)
    save(target/'fit.json',info)
    _,_,samples,_=check(gpu,pack,'review')
    features=target/'features.f32'
    features.write_bytes(samples)
    methods=MODES+('selected',)
    t=clock()
    result=json.loads(subprocess.check_output([
        'node',str(ROOT/'readout.mjs'),MODEL.hex(),str(target),str(features),','.join(methods)]))
    result['process_s']=clock()-t
    save(target/'trace.json',result)
    # Second implementation independently reconstructs scores from serialized bytes.
    rows=unit(samples)
    from struct import unpack_from
    choices={}
    for mode in methods:
        p=np.asarray(result['scores'][mode])
        for j,name in enumerate(CHECKS):
            b=compiled[mode,name]['packet']
            magic,i,a,k,rate,bias=unpack_from('<4s4Bf',b)
            assert magic==b'RVP1' and i==j and sha256(b[:-32]).digest()==b[-32:] and b[12:44]==MODEL
            scales=np.frombuffer(b,'<f4',k,76).astype(float)
            w=np.frombuffer(b[76+4*k:-32],'i1').reshape((k,-1))
            pred=transform(rows,MODES[a])@(w*scales[:,None]).ravel()+bias
            assert np.allclose(pred,p[:,j],rtol=1e-10,atol=1e-10) and np.all((pred>=0)==(p[:,j]>=0))
        choices[mode]=tag(inputs(),[''.join(map(str,line)) for line in (p>=0).astype(int)])
    answers={**controls,**choices}
    answers['mixed']={r['id']:''.join(answers[m][r['id']][j] for j,m in enumerate(info['mixed'])) for r in inputs()}
    save(target/'all.json',answers)
    print('Locked',sha256((target/'all.json').read_bytes()).hexdigest())


if __name__=='__main__':
    if not __debug__:raise SystemExit('Checks required')
    name=sys.argv[1]
    args=list(map(Path,sys.argv[2:]))
    if name=='code': save(args[1],plain(args[0]))
    elif name=='seal':seal(*args)
    elif name=='grade':print(json.dumps(grade(*args),indent=1))
    elif name=='predict':
        assert max(s['case_exact'] for s in grade(args[-2]).values())<58
        predict(*args)
    else:raise SystemExit('Use code, seal, grade or predict')
