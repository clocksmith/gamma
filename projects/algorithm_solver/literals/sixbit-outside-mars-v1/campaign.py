#!/usr/bin/env python3
"""Matched W2 solver comparison with the native Canzar/Marschall core."""
from __future__ import annotations
import argparse, hashlib, itertools, json, os, re, resource, struct, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
LIT=ROOT/'gamma/projects/algorithm_solver/literals'
PANEL=LIT/'capacity-hybrid-certificate-v1'
sys.path.insert(0,str(PANEL))
from baseline_common import suffix_shared_lengths_w2, forced_blocks_w2
import verify_independent as independent
CAP=160
LIMIT=60.0
RAM=4096
ARM='r3_baseline_plus_gated_tree'

def sha(x): return hashlib.sha256(x).hexdigest()

def verify(programs,wordlist):
    if len(wordlist)!=len(set(wordlist)) or not all(wordlist): return False
    index={}
    for e in wordlist:
        if e in programs: return False
        if len(e)==1:
            if not any(e in s for s in programs): return False
        elif len(e.encode('utf-8'))>CAP or sum(e in s for s in programs)<2: return False
        index.setdefault(e[0],[]).append(e)
    for s in programs:
        reach=bytearray(len(s)+1); reach[0]=1
        for i,c in enumerate(s):
            if reach[i]:
                for e in index.get(c,[]):
                    if s.startswith(e,i): reach[i+len(e)]=1
        if not reach[-1]: return False
    return True

def eligible(programs):
    whole=set(programs)
    entries=set(''.join(programs))-whole
    witnesses=suffix_shared_lengths_w2(programs,cap=CAP)
    for row,s in zip(witnesses,programs):
        for i,k in enumerate(row):
            if k<2: continue
            length=len(s[i].encode('utf-8'))
            for j in range(i+1,i+k):
                length+=len(s[j].encode('utf-8'))
                if length>CAP: break
                e=s[i:j+1]
                if e not in whole: entries.add(e)
    return entries

def exhaustive(programs):
    whole=set(programs)
    entries=sorted({s[i:j] for s in programs for i in range(len(s)) for j in range(i+1,len(s)+1)
        if s[i:j] not in whole and (j-i==1 or
            len(s[i:j].encode('utf-8'))<=CAP and sum(s[i:j] in x for x in programs)>=2)})
    for k in range(len(entries)+1):
        for combo in itertools.combinations(entries,k):
            if verify(programs,list(combo)): return k
    return None

def limit_mem():
    kind=resource.RLIMIT_DATA if sys.platform=='darwin' else resource.RLIMIT_AS
    _,hard=resource.getrlimit(kind)
    cap=RAM*1024*1024
    resource.setrlimit(kind,(cap if hard==resource.RLIM_INFINITY else min(cap,hard),hard))

def run_limited(argv, *, input, timeout, **kw):
    if sys.platform != 'darwin':
        return subprocess.run(argv,input=input,timeout=timeout,preexec_fn=limit_mem,**kw)
    # macOS rejects both virtual-size resource limits at this threshold.
    # Symmetric sampled resident-size cap. The worker is a single process:
    # Canzar execs its binary, and the Python worker uses in-process SciPy.
    if kw.pop('capture_output',False):
        kw.update(stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    p=subprocess.Popen(argv,stdin=subprocess.PIPE,**kw)
    deadline=time.monotonic()+timeout
    msg=input
    try:
        while True:
            left=deadline-time.monotonic()
            if left<=0:
                p.kill()
                o,e=p.communicate()
                raise subprocess.TimeoutExpired(argv,timeout,output=o.encode() if isinstance(o,str) else o,stderr=e.encode() if isinstance(e,str) else e)
            try:
                o,e=p.communicate(input=msg,timeout=min(0.25,left))
                return subprocess.CompletedProcess(argv,p.returncode,o,e)
            except subprocess.TimeoutExpired:
                msg=None
                sampled=subprocess.run(['/bin/ps','-o','rss=','-p',str(p.pid)],capture_output=True,text=True)
                rss=sampled.stdout.strip()
                if rss and int(rss)>RAM*1024:
                    p.kill()
                    o,e=p.communicate()
                    marker='\nMARS_RSS_LIMIT\n'
                    return subprocess.CompletedProcess(argv,99,o,e+(marker if isinstance(e,str) else marker.encode()))
    finally:
        if p.poll() is None:
            p.kill();p.wait()

def send_bytes(path, blocks, entries):
    with path.open('wb') as f:
        f.write(struct.pack('<II',len(blocks),len(entries)))
        for e in itertools.chain(blocks,sorted(entries)):
            data=e.encode('utf-8'); f.write(struct.pack('<I',len(data))); f.write(data)

def run_external(id,programs,output,seconds=LIMIT):
    outer=time.monotonic()
    # Preprocessing is charged and externally interrupted along with the native solver.
    req=json.dumps({'id':id,'programs':programs,'output':str(output)}).encode()
    try:
        p=run_limited([sys.executable,'-B',__file__,'external-worker'],input=req,
            stdout=subprocess.PIPE,stderr=subprocess.PIPE,
            timeout=seconds,start_new_session=True)
        rc=p.returncode; log=p.stdout; errors=p.stderr
    except subprocess.TimeoutExpired as e:
        rc=None; log=e.stdout or b''; errors=e.stderr or b''
        # The wrapper execs the solver after preprocessing, so only one child exists.
    elapsed=time.monotonic()-outer
    (output/f'{id}-canzar.log').write_bytes(log+errors)
    data=log.decode('utf-8',errors='replace')
    d=None
    for line in data.splitlines():
        if line.startswith('WITNESS '):
            candidate=[bytes.fromhex(x).decode() for x in line.split()[1:]]
            if not verify(programs,candidate): raise ValueError(f'illegal native witness {id}')
            if d is None or len(candidate)<len(d): d=candidate
    checked_upper=None if d is None else len(d)
    m=re.search(r'^OPTIMAL ([0-9]+)(?:\.0+)?$',data,re.M)
    lb=re.search(r'Root node: lower bound: ([0-9]+)(?:\.0+)?(?:,|$)',data)
    reported_lower=int(lb[1]) if lb else None
    status='timeout' if rc is None else 'error'
    if rc==0 and m:
        status='solver_optimal'; reported_lower=int(m[1])
        if checked_upper!=reported_lower: raise ValueError(f'incumbent/optimal mismatch {id}')
    elif rc==0 and 'INFEASIBLE' in data: status='solver_infeasible'
    elif rc==99 and b'MARS_RSS_LIMIT' in errors: status='memory_limit'
    if checked_upper is not None and reported_lower is not None and reported_lower>checked_upper:
        raise ValueError(f'lower exceeds upper {id}')
    return {'status':status,'returncode':rc,'wall_seconds':round(elapsed,6),
            'checked_upper':checked_upper,'solver_reported_lower':reported_lower,
            'dictionary':d,'checked_lower':None,
            'preflight':data.splitlines()[0] if data.startswith('MODEL ') else None}

def external_worker():
    r=json.load(sys.stdin); blocks=forced_blocks_w2(r['programs'])
    entries=eligible(r['programs'])
    original=ROOT/'stringcover-w2'
    path=Path(r['output'])/(r['id']+'.w2')
    send_bytes(path,blocks,entries)
    print('MODEL',json.dumps({'blocks':len(blocks),'entries':len(entries),
        'upstream_intervals':sum((n:=len(x.encode()))*(n+1)//2 for x in blocks),
        'manifest_sha256':sha(path.read_bytes())}),flush=True)
    os.execv(original,[str(original),str(path)])

def read_cases(setname):
    if setname=='a08':
        doc=json.loads((LIT/'capacity-deficit-race-v1/instances-a.json').read_text())
        return {'A08':doc['corpora']['A08']}
    data={}
    for f in ['instances-hard.json','instances-ordinary.json']:
        data.update(json.loads((PANEL/f).read_text())['corpora'])
    return data

def check_pins(case):
    for s,f in zip(case['programs'],case['files'],strict=True):
        b=s.encode('utf-8'); assert len(b)==f['bytes'] and sha(b)==f['sha256'],f['path']

def smoke(out):
    fixtures=[
        (['xpq','ypq'],3),
        (['xq\nr','yq\nr'],3),
        (['xabab','ycd'],6),
        (['ab','xabz'],4),
        (['x\0q','y\0q'],3),
        (['xéq','yéq'],3),
        (['a','xa'],None),
    ]
    a='é'*80; b='é'*79+'abc'
    # 160 vs 161/162 UTF-8 bytes, and repeated occurrences within one file.
    assert len(a.encode())==160 and len(b.encode())==161
    assert a in eligible(['x'+a,'y'+a])
    assert b not in eligible(['x'+b,'y'+b])
    assert 'ab' not in eligible(['xabab','ycd'])
    assert 'ab' not in eligible(['ab','xabz'])
    rows=[]
    for i,(p,k) in enumerate(fixtures):
        assert exhaustive(p)==k,(i,exhaustive(p),k)
        r=run_external(f'toy-{i}',p,out,8)
        assert r['status']==('solver_infeasible' if k is None else 'solver_optimal'),(i,r)
        assert r['checked_upper']==k,(i,r)
        rows.append({'programs':p,'expected':k,**r})
        print('PASS',i,k,flush=True)
    # Native transport can carry and count one 160-byte entry with embedded multibyte chars.
    for i,(p,k) in enumerate([(['x'+a,'y'+a],3),(['x'+b,'y'+b],4)]):
        r=run_external(f'cap-{i}',p,out,15)
        # The long native relaxation need not finish in this smoke window. Model feasibility
        # is tested separately below with independent admissibility and exact replay.
        assert r['status']=='solver_optimal' and r['checked_upper']==k,r
        if r['checked_upper'] is not None: assert r['checked_upper']>=k,r
        rows.append({'programs':p,'expected_minimum_lower':k,**r})
    assert verify(['x'+a,'y'+a],['x','y',a])
    assert not verify(['x'+b,'y'+b],['x','y',b])
    save(out/'smoke.json',rows)

def save(path,result):
    p=path.with_suffix('.tmp')
    p.write_text(json.dumps(result,indent=2,ensure_ascii=True)+'\n')
    p.replace(path)

def frozen_questions():
    i=json.loads((PANEL/'evidence-release-v1/per-budget-evidence-index.json').read_text())
    rr=i['per_budget_index'][ARM]
    rows={}
    for v in rr:
        cid=v['corpus_id']
        q=rows.setdefault(cid,{'rank':v['rank'],'alphabet':v['alphabet'],'budgets':[]})
        assert q['rank']==v['rank'] and q['alphabet']==v['alphabet']
        q['budgets'].append(v['budget_k'])
    assert len(rows)==73 and sum(len(v['budgets']) for v in rows.values())==225
    return rows

def run_ours(id,programs,out,question):
    req={'corpus_id':id,'programs':programs,'arm':ARM,
         'wall_limit_s':LIMIT,'mem_mib':RAM,'rule_path':None}
    t=time.monotonic()
    try:
        p=run_limited([sys.executable,'-B',str(PANEL/'run.py'),'--worker'],
            input=json.dumps(req),capture_output=True,text=True,
            timeout=LIMIT,start_new_session=True)
    except subprocess.TimeoutExpired as e:
        (out/f'{id}-sixbit.log').write_bytes((e.stdout or b'')+(e.stderr or b''))
        return {'status':'timeout','wall_seconds':round(time.monotonic()-t,6),
            'checked_lower':None,'checked_upper':None,'solver_reported_lower':None}
    elapsed=time.monotonic()-t
    (out/f'{id}-sixbit.log').write_text(p.stderr)
    if p.returncode:
        return {'status':'memory_limit' if p.returncode==99 and 'MARS_RSS_LIMIT' in p.stderr else 'error','returncode':p.returncode,'wall_seconds':round(elapsed,6),
            'checked_lower':None,'checked_upper':None,'solver_reported_lower':None}
    r=json.loads(p.stdout)
    assert r['rank']==question['rank'],(id,r['rank'],question['rank'])
    t=time.monotonic()
    d=r.get('dictionary')
    if d is None:
        d=sorted(set(''.join(programs)))
    assert verify(programs,d),id
    # Independent arithmetic recheck of the frozen rank witness; never consume the
    # other arm's results. Certificate and dictionary comparison occurs off-clock.
    blocks=independent.compute_forced_blocks_w2(programs)
    alphabet=sorted(set(''.join(programs))); col={c:i for i,c in enumerate(alphabet)}
    candidate=r['certificate']
    prime,base=(1000000007,2)
    if candidate is not None:
        proof=independent.verify_certificate(programs,candidate,enforce_caps=False)
        accepted=proof['within_hard_caps']
    else:
        proof=None; accepted=False
    if proof is not None and accepted and proof['certified_lower_bound']>=r['rank']:
        checked_lower=proof['certified_lower_bound']
    else:
        def rank(p,b):
            vs=[]
            for word in blocks:
                v=[0]*len(col); power=1
                for c in word:
                    j=col[c];v[j]=(v[j]+power)%p;power=(power*b)%p
                vs.append(v)
            return len(independent.rref_rows(vs,p))
        checked_lower=max(rank(prime,base),rank(998244353,3))
        assert checked_lower==r['rank'],(id,checked_lower,r['rank'])
    assert checked_lower<=len(d),id
    return {'status':'completed','wall_seconds':round(elapsed,6),
        'verification_wall_seconds':round(time.monotonic()-t,6),
        'checked_lower':checked_lower,'checked_upper':len(d),'dictionary':d,
        'solver_reported_lower':r['solver_reported_interval'][0],
        'proof_verification':proof,'raw':r}

def run_campaign(setname,out,shard=0,shards=1):
    data=read_cases(setname)
    questions=frozen_questions() if setname=='panel' else {'A08':{'rank':67,'budgets':[70,71,72]}}
    assert set(questions)==set(data)
    if hasattr(os,'sched_getaffinity'):
        cpus=sorted(os.sched_getaffinity(0))
        assert shards<=len(cpus)
        cpu=cpus[shard];os.sched_setaffinity(0,{cpu})
    else:
        cpu=None
    for i,(cid,case) in enumerate(data.items()):
        if i%shards!=shard:continue
        path=out/(cid+'.json')
        if path.exists(): continue
        check_pins(case)
        p=case['programs'];q=questions[cid]
        def us(): return run_ours(cid,p,out,q)
        def them(): return run_external(cid,p,out)
        if (i//shards)%2: outside=them(); ours=us()
        else: ours=us(); outside=them()
        budgets=sorted(q['budgets'])
        save(path,{'id':cid,'budgets':budgets,'core':cpu,'memory_limit_kind':'rss-polled-at-250ms' if sys.platform=='darwin' else 'RLIMIT_AS','memory_cap_mib':RAM,'wall_cap_seconds':LIMIT,
            'source_files':case['files'],'sixbit':ours,'canzar':outside})
        print(cid,budgets,ours['status'],ours['checked_lower'],ours['checked_upper'],
              outside['status'],outside['solver_reported_lower'],outside['checked_upper'],flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('phase',choices=['external-worker','smoke','a08','panel'])
    parser.add_argument('--shards',type=int,default=1)
    parser.add_argument('--shard',type=int,default=0)
    args=parser.parse_args()
    if args.phase=='external-worker':return external_worker()
    out=ROOT/'results'/args.phase;out.mkdir(parents=True,exist_ok=True)
    if args.phase=='smoke':smoke(out)
    else:run_campaign(args.phase,out,args.shard,args.shards)
if __name__=='__main__':main()
