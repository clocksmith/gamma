"""Recompute development outcomes from indices and hashes, without importing the learner."""
from __future__ import annotations
import hashlib, json, math, re, struct, sys
from collections import Counter
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
ROOT = 'db5164e8ccda3779561ba5ad76cc63f262c00b8a346c5c282b3c816ffe896a3b'
SITE = 'bc571fffd7e9061347c136e88631b428aff60dd37b9eb4cb25852aac5f4724cc'
PROBE = '1d71fc86783e4a2802809948aee26ff880505c4f451467cbce625623786b307d'
RESERVE = '7044c0dd6f4dfb0b757063b26938e418e1785578ecaf23fc37c57257fcb6cba5'
RANKS = (4,32,1,2,8,16)
ARMS = ('base',*('r'+str(k) for k in RANKS),'examples')
SITES = {'11':3,'17':3,'23':1}
YES, NO = 146946,145914


def require(ok, where):
    if not ok:
        raise ValueError(where)


def unique(pairs):
    out = dict(pairs)
    require(len(out)==len(pairs),'duplicate JSON key')
    return out


def loads(text):
    return json.loads(text,object_pairs_hook=unique,parse_constant=lambda key:require(False,key))


def read(path):
    return loads(Path(path).read_bytes())


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(x):
    return sha(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode())


def stamp(x):
    return isinstance(x,str) and bool(re.fullmatch('[0-9a-f]{64}',x))


def close(x,y,tol=1.e-9):
    return math.isfinite(x) and math.isfinite(y) and math.isclose(x,y,rel_tol=tol,abs_tol=1.e-11)


def fields(q, expected, where):
    require(all(q[k]==v for k,v in expected.items()),where)


def development():
    ix = read(HERE/'slot-layout.json')
    plan = read(HERE/'schedule.json')
    veto = read(HERE/'veto.json')
    require(ix['fresh']==dict(count=192,digest=RESERVE),'reserve')
    require(plan['inputs']==veto['inputs']==ix['inputs']==read(HERE/'input-proof.json')['inputs'],'staged')
    require(veto['whole']==ROOT and veto['eligible'] and len(veto['arms'])==12 and
            veto['strongest']==max(x['exact'] for x in veto['arms'].values())==38,'outside')
    require(tuple(plan['ranks'])==RANKS,'ranks')
    cases = {}
    for split,num in (('fit',8),('dev',4)):
        rows = ix['cases'][split]
        labels = Counter(q['action'] for q in rows)
        require(len(labels)==32 and set(labels.values())=={num} and len({q['scenario'] for q in rows})==14,split)
        cases[split] = {q['case']:q for q in rows}
    for f in ('case','answer','source'):
        require(len({q[f] for group in cases.values() for q in group.values()})==384,'split '+f)
    require(sum(z['length'] for z in cases['fit'].values())==3611,'targets')
    for j in range(4):
        blocks = plan['fit'][str(j)]
        ids = sorted(cases['fit'],key=lambda k:sha(f'IW12/gen/{j}/{k}'.encode()))
        require(len(blocks)==32 and [k for b in blocks for k in b['keys']]==ids,'fit order')
        for b in blocks:
            require(len(b['keys'])==8 and b['n']==sum(cases['fit'][k]['length'] for k in b['keys']) and
                    0<b['nodes']<=900,'block')
    for b in plan['requests'].values():
        require(sorted(k for row in b for k in row['keys'])==sorted(cases['dev']),'requests')
    require(set(plan['demo_ids'])==set(cases['dev']) and all(len(v)==len(set(v))==4 and
            set(v)<=set(cases['fit']) for v in plan['demo_ids'].values()),'retrieval')
    return ix,plan,cases,veto


def observations(items,cases):
    """Recount without the grammar, using ordered (field, hash(value)) tuples."""
    require(set(items)==set(cases) and len(items)==128,'development keys')
    total = Counter()
    for key,meta in cases.items():
        v = items[key]
        f,g = v['expected'],v['observed']
        require([k for k,_ in f]==meta['slots'] and all(stamp(h) for _,h in f+g),'fields')
        require(all(stamp(v[m]) for m in ('title','id_hash','normalized','surface')),'text hashes')
        term = v['ended']
        require(type(term) is bool and 1<=v['n']<=48 and (term or v['n']==48),'termination')
        valid = term and bool(g)
        require(term or not g,'incomplete response')
        action = term and v['title']==sha(meta['action'].encode())
        arguments = valid and g==f
        exact = action and arguments
        require((term and v['normalized']==meta['answer'])==exact,'grammar vs. string equality')
        counters = dict(valid=valid,ended=term,action=action,arguments=arguments,exact=exact,
                        literal=term and v['surface']==meta['answer'])
        for name,bit in counters.items():
            require(v[name] is bit,'item '+name)
            total[name] += bit
    return dict(total)


def probes(row):
    gold = [YES if v['gold']=='YES' else NO for v in read(HERE/'../../inkling_warp_v11/signed/retain.json')]
    require(len(gold)==16 and stamp(row['sha']),'retention')
    binary,full = set(),set()
    for j,(y,n,k,want) in enumerate(zip(row['yes'],row['no'],row['top'],gold,strict=True)):
        require(math.isfinite(y) and math.isfinite(n) and type(k) is int and 0<=k<200058,'factual logits')
        # A tie is not an affirmative decision. The NO token also has smaller index.
        guess = YES if y>n else NO
        if guess==want:binary.add(j)
        if k==want:full.add(j)
        require(k not in (YES,NO) or k==guess,'factual readout')
    return binary,full


def opening(q,ix):
    require(q['root']==SITE and q['whole']==ROOT and q['inputs']==ix['inputs'],'wrong model')
    v = q['probes']
    require(v['sha']==PROBE and probes(v)==(set(range(16))-{2},)*2,'baseline checks')
    checks = q['parity']['checks']
    require(len(checks)==4 and all(len(x['error'])==len(x['direct'])==4 and x['direct']==x['cached'] and
            0<=min(x['error'])<=max(x['error'])<=.25 for x in checks),'cache verification')
    return v


def packet(raw,r,meta):
    require(len(raw)==64512*r+48==meta['bytes'] and sha(raw)==meta['sha'],'file')
    require(raw[:16]==b'RA12'+bytes([1,r,0,0])+bytes.fromhex('ddc09c8c476cdecd'),'header')
    require(hashlib.sha256(raw[:-32]).digest()==raw[-32:],'check bytes')
    require(all(math.isfinite(x) for x, in struct.iter_unpack('<f',memoryview(raw)[16:-32])),'float payload')


def factors(raw,r,end):
    """Optional independent BA spectrum via the two Gram matrices, no 2304 x 3072 product."""
    import numpy as np
    pos = 16
    for i in SITES:
        a = np.frombuffer(raw,dtype='<f4',offset=pos,count=3072*r).reshape(r,-1).astype('d')
        pos += 3072*r*4
        b = np.frombuffer(raw,dtype='<f4',offset=pos,count=2304*r).reshape(-1,r).astype('d')
        pos += 2304*r*4
        l = np.linalg.cholesky(a@a.T)
        values = np.sqrt(np.maximum(np.linalg.eigvalsh(l.T@(b.T@b)@l),0))[::-1]
        require(np.allclose(values,end[i]['values'],rtol=1.e-6,atol=1.e-8),'realized spectrum')
    require(pos==len(raw)-32,'words')


def spectrum(q,r):
    v = q['values']
    require(len(v)==r and 0<min(v) and sorted(v,reverse=True)==v,'singular values')
    total = math.fsum(x*x for x in v)
    p = [x*x/total for x in v]
    require(close(q['norm'],math.sqrt(total)) and close(q['stable'],1/p[0]) and
            close(q['participation'],1/math.fsum(x*x for x in p)) and
            close(q['effective'],math.exp(-math.fsum(x*math.log(x) for x in p))),'rank measures')
    require(all(close(q['captured'][str(k)],math.fsum(p[:k])) for k in RANKS),'cumulative energy')


def history(q,meta):
    fields(q,meta,'wrong example batch')
    require(q['seconds']>0 and math.isfinite(q['loss']) and q['loss']>=0 and
            type(q['hits']) is int and 0<=q['hits']<=q['n'],'loss or hits')


def first(q,plan):
    require(q['tokens']==3611 and q['head']['points']==4 and 0<=q['head']['relative']<1.e-4,'readout')
    for j,(row,m) in enumerate(zip(q['batches'],plan['fit']['0'],strict=True)):
        history(row,m)
        require(row['step']==j,'seed order')
    total = math.fsum(z['loss']*z['n'] for z in q['batches'])
    require(close(q['original_nll'],total/q['tokens']),'initial NLL')
    require(0<sum(x['seconds'] for x in q['batches'])<=q['model_s']<=q['seconds'],'initial time')
    require(set(q['taps'])==set(q['energy'])==set(SITES),'model sites')
    for site,count in SITES.items():
        cut = q['taps'][site]
        require(len(cut['products'])==cut['calls']==count and
                0<=cut['relative']<1.e-4 and cut['norm']>0,'sum of visit gradients')
        rec = q['energy'][site]
        s = rec['top']
        require(stamp(rec['sha']) and rec['target']>0 and sorted(s,reverse=True)==s and
                len(s)==32 and min(s)>0 and math.isfinite(rec['total']) and
                math.fsum(v*v for v in s)<=rec['total']**2*(1+1.e-9),'first spectrum')
        require(all(close(math.fsum((v/rec['total'])**2 for v in s[:r]),rec['captured'][str(r)])
                    for r in RANKS),'initial energy')
def fit(folder,r,plan,initial,arrays):
    name = 'r'+str(r)
    q = read(folder/(name+'-fit.json'))
    require(q['rank']==r and q['active']==64512*r and len(q['steps'])==96,'rank budget')
    raw = (folder/(name+'.bin')).read_bytes()
    packet(raw,r,q['packet'])
    if arrays:factors(raw,r,q['end'])
    for j,row in enumerate(q['steps']):
        epoch = 1+j//32
        history(row,plan['fit'][str(epoch)][j%32])
        scale = (j+1)/6 if j<6 else math.cos(math.pi*(j-5)/182)**2
        require(row['epoch']==epoch and row['step']==j and
                close(row['lr'],.0016*(4/r)**.25*scale) and math.isfinite(row['grad']) and
                row['grad']>=0,'optimization schedule')
    require(sum(x['seconds'] for x in q['steps'])<=q['seconds'],'fit timing')
    for site in SITES:
        v = initial['energy'][site]
        a,b = q['start'][site],q['end'][site]
        spectrum(a,r)
        spectrum(b,r)
        require(close(a['norm'],v['target'],3.e-5),'start movement')
        # The initializer shares only the original site gradient. Compare all singular values.
        target = math.hypot(*v['top'][:r])
        require(all(close(x,y*v['target']/target,2.e-4) for x,y in
                zip(a['values'],v['top'][:r],strict=True)),'initial spectrum')
    return q


def diagnostic(folder,tag,plan,fit_cases):
    z = read(folder/(tag+'-training.json'))
    for b,v in zip(z['work'],plan['fit']['0'],strict=True):
        fields(b,v,'teacher forcing batch')
    require(z['arm']==tag and set(z['examples'])==set(fit_cases),'teacher forcing partition')
    n,hit,complete = 0,0,0
    errors = []
    for k,v in z['examples'].items():
        meta = fit_cases[k]
        flags = v['correct']
        require(len(v['nll'])==len(flags)==meta['length'] and stamp(v['predicted']) and
                all(type(f) is bool for f in flags),'training mask')
        require(all(math.isfinite(e) and e>=0 and (ok or e>=math.log(2)-1.e-5)
                    for e,ok in zip(v['nll'],flags,strict=True)),'training cross entropy')
        require(all(flags)==(v['predicted']==meta['goal']),'training sequence identity')
        hit += sum(flags)
        n += len(flags)
        complete += all(flags)
        errors.extend(v['nll'])
    require(n==3611 and hit==z['hit'] and complete==z['complete'] and
            close(math.fsum(errors)/n,z['nll']),'training totals')
    return z


def generation(folder,tag,plan,cases):
    q = read(folder/(tag+'.json'))
    scored = read(folder/(tag+'-score.json'))
    require(q['rows']==128 and tag==scored['arm']==q['name'] and stamp(q['sha']) and
            q['sha']==scored['sha'],'output commitment')
    items = scored['results']
    counts = observations(items,cases)
    require(counts==scored['metrics'],'generation count')
    group = 'examples' if tag=='examples' else 'base'
    calls = plan['requests'][group]
    seen = set()
    for v,m in zip(q['batches'],calls,strict=True):
        fields(v,dict(inputs=m['stored'],keys=m['keys'],prefix=m['prefix'],nodes=m['nodes'],cap=48),'inputs')
        n = [items[k]['n'] for k in m['keys']]
        require(not seen.intersection(v['keys']) and v['emitted']==sum(n),'tokens')
        seen.update(v['keys'])
        require([k for k,_ in v['elapsed']]==[sum(x>j for x in n) for j in range(1,max(n))],'decode schedule')
        require(close(v['prefill_s']+v['decode_s'],v['seconds']) and
                sum(t for _,t in v['elapsed'])<=v['decode_s'] and v['cache_bytes']>0 and
                stamp(v['first_logits']) and stamp(v['output_ids']),'decode audit')
    require(seen==set(cases) and q['tokens']==sum(x['n'] for x in items.values()) and
            sum(b['seconds'] for b in q['batches'])<=q['seconds'],'complete pass')
    return q,scored


def outcomes(folder,tag,base_probes):
    v = read(folder/(tag+'-retention.json'))
    clear = read(folder/(tag+'-clear.json'))
    require(clear['root']==SITE and clear['restore']==base_probes,'restored all probes')
    require((clear['retrieval_s']>0)==(tag=='examples'),'retrieval charge')
    if tag in ('base','examples'):
        fields(v,base_probes,'unmodified factual probes')
        require(v['rms']==v['maximum']==0,'baseline probe equality')
    changed = sum(k!=m for k,m in zip(base_probes['top'],v['top'],strict=True))
    require(v['changed']==changed and 0<=v['rms']<=v['maximum'],'changed readouts')
    binary,full = probes(v)
    initial,wide = probes(base_probes)
    return clear,dict(binary=len(binary),full=len(full),lost_binary=sorted(initial-binary),
                      lost_full=sorted(wide-full),changed=changed,rms=v['rms'],maximum=v['maximum'])


def decide(runs,outside):
    high,small = runs['r32'],runs['r4']
    delta = high['exact']-small['exact']
    keep = high['retention']
    tests = dict(external=outside<64,rank_gap=delta>=20,
                 beats_base=high['exact']>runs['base']['exact'],
                 beats_retrieval=high['exact']>runs['examples']['exact'],
                 beats_external=high['exact']>outside,
                 retained=not keep['lost_binary'] and not keep['lost_full'],
                 fit=5*high['fit_hits']>=4*3611)
    return dict(checks=tests,eligible=all(tests.values()),net=delta,pp=100*delta/128)


def compare(a,b,dev):
    # B compared with A. Conditional overlap is descriptive on this development panel.
    w = Counter()
    for k in dev:
        x,y = a[k],b[k]
        require(x['expected']==y['expected'],'reference parity')
        w['win' if y['exact'] and not x['exact'] else 'loss' if x['exact'] and not y['exact']
          else 'both' if x['exact'] else 'neither'] += 1
        w['same_tokens'] += x['id_hash']==y['id_hash']
    return {k:w[k] for k in ('win','loss','both','neither','same_tokens')}


def recount(folder,arrays=False):
    """Walk the entire chronological log. A partial sweep can never pass a gate."""
    ix,plan,panels,veto = development()
    dev = panels['dev']
    events = [loads(s) for s in (folder/'call-log.jsonl').read_bytes().splitlines()]
    stamps = [v['when'] for v in events[1:]]
    require(stamps==sorted(stamps),'log chronology')
    stream = iter(events)
    def expect(kind,**more):
        e = next(stream)
        fields(e,dict(event=kind,**more),'event '+kind)
        return e
    loaded = expect('loaded',threads=6)
    op = read(folder/'opening.json')
    base_probes = opening(op,ix)
    expect('opened',root=SITE)
    initial = read(folder/'initial.json')
    first(initial,plan)
    for v in initial['batches']:
        expect('gradient',**v)
    # Integer dictionary keys are sorted numerically in the original event.
    whole = {int(k):dict(v,captured={int(j):p for j,p in v['captured'].items()})
             for k,v in initial['energy'].items()}
    expect('seeded',seconds=initial['seconds'],loss=initial['original_nll'],hash=pin(whole))
    final = {}
    for r in RANKS:
        name = 'r'+str(r)
        expect('fit-start',arm=name)
        z = fit(folder,r,plan,initial,arrays)
        for v in z['steps']:
            expect('update',arm=name,**v)
        final[name] = z
        expect('frozen',arm=name,seconds=z['seconds'],**z['packet'])
    frozen = expect('all-frozen')
    require(frozen['seconds']>=op['elapsed']+initial['seconds']+sum(q['seconds'] for q in final.values()),'freeze time')
    runs,items = {},{}
    for name in ARMS:
        a = {}
        if name in final:
            z = final[name]
            tr = diagnostic(folder,name,plan,panels['fit'])
            for j in (0,7,15,23,31):
                expect('training-check',arm=name,batch=j)
            expect('train-result',arm=name,targets=tr['complete'],hits=tr['hit'],nll=tr['nll'],seconds=tr['time_s'])
            a = dict(fit_loss=tr['nll'],fit_hits=tr['hit'],fit_whole=tr['complete'],fit_s=z['seconds']+initial['seconds'],
                     packet=z['packet']['bytes'],payload=z['active'],check_s=tr['time_s'],
                     rank={k:v['effective'] for k,v in z['end'].items()})
        gen,score = generation(folder,name,plan,dev)
        clear,ret = outcomes(folder,name,base_probes)
        bb = gen['batches']
        for j,b in enumerate(bb):
            expect('calls',arm=name,batch=j,seconds=b['seconds'],tokens=b['emitted'],sha=b['output_ids'])
        expect('generated',arm=name,sha=gen['sha'],seconds=gen['seconds'])
        expect('cleared',arm=name,root=SITE,s=clear['seconds'])
        items[name] = score['results']
        runs[name] = dict(**a,**score['metrics'],retention=ret,seconds=gen['seconds'],load_s=clear['load'],
                retrieval_s=clear['retrieval_s'],prefill_s=sum(v['prefill_s'] for v in bb),
                decode_s=sum(v['decode_s'] for v in bb),input_tokens=sum(v['prefix'] for v in bb),
                nodes=sum(v['nodes'] for v in bb),generated=gen['tokens'],groups=len(bb),
                max_history=max(v['cache_bytes'] for v in bb))
    closeout = read(folder/'closing.json')
    fields(closeout,dict(full=ROOT,probe=PROBE,root=SITE),'full checkpoint or final logits')
    end = expect('complete',whole=ROOT,root=SITE)
    require(next(stream,None) is None and end['s']>=closeout['elapsed'] and
            closeout['peak']<=end['rss'] and max(e['rss'] for e in events[1:])==end['rss'],'completion')
    gate = decide(runs,veto['strongest'])
    denominator = compare(items['r4'],items['r32'],dev)
    require(gate['net']==denominator['win']-denominator['loss'],'paired gap')
    challenger = max(veto['arms'],key=lambda x:veto['arms'][x]['exact'])
    ext = read(HERE/'outside'/(challenger+'-score.json'))['results']
    against = {k:compare(values,items['r32'],dev) for k,values in {**items,challenger:ext}.items() if k!='r32'}
    return dict(decision=gate,paired=against,external=challenger,arms=runs,events=len(events),seconds=closeout['elapsed'],
        mapped=loaded['mapped'],peak_kib=closeout['peak'],initial_s=initial['seconds'],initial_loss=initial['original_nll'],
        fit_hits=sum(v['hits'] for v in initial['batches']),initial={k:v['captured'] for k,v in initial['energy'].items()},
        max_cache_error=max(e for q in op['parity']['checks'] for e in q['error']),
        fresh_hash=RESERVE,whole=ROOT,sites=SITE,probes=PROBE)


if __name__=='__main__':
    result = recount(HERE/'slot-ranks','--arrays' in sys.argv[1:])
    print(json.dumps(result,indent=1,sort_keys=True,allow_nan=False))
