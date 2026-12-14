"""Read-only audit of the four matrix runs. No runtime, tensor or native code."""
import hashlib,json,math,struct
from pathlib import Path

DATA=Path(__file__).resolve().parent
CODE=DATA.parent/'generation/functions-run'
S=('11','17','23')
H,W=2304,3072
METHOD=dict(A='sibling',B='cross',C='real',T='shift',Q='q2')
ALL='ABCQTU'
CHAIN=('A','AB','ABC','BC','C','','B','BA','A','')
NAMES=('ordinary','fine','ordered','reverse')

def need(q,message):
    if not q:raise ValueError(message)


def read(p):
    return json.loads(Path(p).read_bytes())


def sha(x):
    return hashlib.sha256(x).hexdigest()


def fingerprints():
    """Reconstruct U directly from the disabled fit, with an independent encoder."""
    blobs={n:(CODE/(label+'.bin')).read_bytes() for n,label in METHOD.items()}
    terms=(CODE/'no-both.bin').read_bytes()
    scales=read(DATA.parent/'punctuation/images.json')
    u=b'US12\x01\x01\x03\x00'+terms[8:16]
    for j,k in enumerate(S):
        step=terms[16+1348*j:16+1348*(j+1)]
        need(step[:3]==bytes([int(k),0,0]),'disabled fit')
        u+=step[:4]+struct.pack('<d',scales[k]['U']['scale'])+step[4:388]
        u+=b''.join(step[t+3:t+5] for t in range(388,len(step),5))
    u+=hashlib.sha256(u).digest()
    need(len(u)==2388,'scaled shift length')
    blobs['U']=u
    return {k:sha(v) for k,v in blobs.items()}


def inspect(row,ops,state,full):
    need(row['operations']==ops>0,'operation count')
    need(set(row['site'])==set(S),'all three sites')
    need(row['total']==[sum(t) for t in zip(*row['site'].values())],'three-site total')
    need(len(bytes.fromhex(row['sha']))==32,'digest')
    for v in row['site'].values():
        need(v[:2]==[0,0],'bad address or overflow')
        need(len(v)==5 and all(type(i)==int and i>=0 for i in v),'counters')
        per=H*(W if state=='Q' else 2048)
        need(v[4]==per*ops and v[3]<=per and v[2]<=v[4],'address count')
        if full:need(v[2]==0,'skipped')
    return row['parameters']


def pooled(row):
    s=list(row['stats'].values())
    def total(key):
        return sum(t[key] for t in s)
    for t in s:
        need(all(math.isfinite(t[k]) and t[k]>=0 for k in ('loss','energy','max_error','grid_loss','grid_energy')),'value')
        need(t['energy']>0 and t['grid_energy']>0,'zero target')
    return dict(dropped=total('skipped'),changed=total('changed'),
                relative=math.sqrt(total('loss')/total('energy')),
                grid=math.sqrt(total('grid_loss')/total('grid_energy')),
                largest=max(t['max_error'] for t in s))


def inspect_all(lines):
    first,*workers=lines
    full=read(DATA.parent/'inference/full.json')
    need(first==dict(event='start',origin=full['base'],packets=fingerprints()),'origin and programs')
    need(len(workers)==4,'four modes')
    base=first['origin']
    summary={}
    moves=0
    work={}
    for mode,w in enumerate(workers):
        active=mode>=2
        need(w['root']==base and w['domain']==mode,'starting state')
        seen=w['singles']
        need(set(seen)==set(ALL).union(('AB','BA','ABC','BC') if active else ()),'programs')
        states={'':base}
        accepted=None
        for k,t in seen.items():
            need(set(t)=={'install','undo','stats'},'reject or incomplete')
            a,b=t['install'],t['undo']
            for rec in (a,b):
                size=inspect(rec,len(k),k,active)
                need(size==work.setdefault(k,size),'workspace')
                moves+=1
            need(a['site']==b['site'] and b['sha']==base and a['sha']!=base,'inverse')
            states[k]=a['sha']
            need(set(t['stats'])==set(S),'reference sites')
            eligible=[]
            for i in S:
                rec=t['stats'][i]
                eligible.append(rec['accepted'])
                need(rec['words']==H*W and 0<=rec['accepted']<=rec['words'],'eligible')
                need(a['site'][i][2:4]==[rec['skipped'],rec['changed']],'reference counts')
                need(len(bytes.fromhex(rec['digest']))==32,'per-site digest')
                if mode==0 and k in 'QU':
                    old=full['targets'][k][i]
                    # Earlier 'skipped' counts nonzero intentions only. 'excluded' also
                    # counts the inactive third heads. Here count all requested addresses.
                    drops=old['excluded']-(H*W//3 if k=='U' else 0)
                    need(old['skipped']<=drops and math.isclose(old['error'],rec['loss'],rel_tol=2e-14),'past loss')
                    need((drops,old['moved'],old['sha'])==(rec['skipped'],rec['changed'],rec['digest']),'past merge')
                if len(k)==1:
                    prev=workers[0]['singles'][k]['stats'][i]
                    need((prev['energy'],prev['grid_energy'])==(rec['energy'],rec['grid_energy']),'changed target')
            if accepted is None:accepted=eligible
            need(accepted==eligible,'same starting domain')
            if mode==0 and k in 'ABCT':
                old=read(CODE/(METHOD[k]+'-fit.json'))['checks']['entry']
                need(old['states']==a['sha'],'past generation')
        need(len(set(states.values()))==len(states),'state collision')
        trail=w['path']
        need(tuple(p['wanted'] for p in trail)==(CHAIN if active else ()),'chain')
        prev=''
        for action in trail:
            key=action['wanted']
            common=0
            for x,y in zip(prev,key):
                if x!=y:break
                common+=1
            n=len(key)+len(prev)-2*common
            memory=inspect(action,n,key,active)
            need(memory==work['A']*n and action['sha']==states[key],'mixed state')
            prev=key
            moves+=1
        missed=3*H*W-sum(accepted)
        if active:need(missed==0 and trail[3]['operations']==5 and not prev,'coverage and peel')
        summary[NAMES[mode]]=dict(ineligible=missed,single={k:pooled(seen[k]) for k in ALL})
    gain={}
    for k in ALL:
        def metric(name):
            return summary[name]['single'][k]['relative']
        gain[k]={name:metric(name)/metric('reverse') for name in NAMES[:3]}
    promote=all(gain[k]['ordinary']>=10 and gain[k]['fine']>=2 for k in 'AQ')
    return dict(moves=moves,expanded_bytes=work,results=summary,ratio_to_reverse=gain,
                numerical_gate=promote,original=base)


def table(r):
    print('# Accuracy of the physical update\n')
    print('The same six programs start from the same three resident matrices. Relative errors are percentages of intended movement. An address is a requested word, including the second half of a skipped pair. The first two columns report dropped addresses in the coarse and simple fine encodings. Both complete encodings dropped zero.\n')
    print('| Program | Coarse drops | Fine drops | Coarse % | Fine % | Ordered % | Reverse % | Coarse / reverse | Fine / reverse |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for k in ALL:
        rows=[x['single'][k] for x in r['results'].values()]
        factor=r['ratio_to_reverse'][k]
        print(f"| {k} | {rows[0]['dropped']:,} | {rows[1]['dropped']} | "+' | '.join(f"{t['relative']*100:.6f}" for t in rows)+f" | {factor['ordinary']:.1f} | {factor['fine']:.1f} |")
    print('\nThe secondary target rounds Q and U to an integer increment. For the others the primary target is already discrete. Maximum errors are in weight units against the primary target. The worst entry and the norm across all entries need not improve together.\n')
    print('| Program | Ordered max | Reverse max | Reverse grid error % | Changed by reverse | Expanded parameter bytes |')
    print('|---|---:|---:|---:|---:|---:|')
    for k in ALL:
        a,b=[r['results'][name]['single'][k] for name in ('ordered','reverse')]
        print(f"| {k} | {a['largest']:.6g} | {b['largest']:.6g} | {b['grid']*100:.6f} | {b['changed']:,} | {r['expanded_bytes'][k]:,} |")
    print(f"\n{r['moves']} accepted state changes. Both five-step removals reached the independently installed BC state and both streams returned to the original hash. The numerical gate {'passed' if r['numerical_gate'] else 'failed'}.")
    print('\nA pairs siblings. B crosses groups. C applies three real shears. T uses a fitted shift. Q merges a two-bit rank-one LoRA. U rescales the shift from A. No language outputs enter this comparison.')


if __name__=='__main__':
    import sys
    r=inspect_all([json.loads(t) for t in (DATA/'observed.jsonl').read_bytes().splitlines()])
    if sys.argv[1:]==['--table']:table(r)
    else:print(json.dumps(r,indent=1,allow_nan=False))
