"""Audit the claims from records using only the Python standard library."""
from __future__ import annotations
from fractions import Fraction as F
from pathlib import Path
from itertools import product
import json,math

def need(q,s):
    if not q:raise ValueError(s)


def read(file):
    return json.loads(Path(file).read_bytes())


def lines(file):
    return [json.loads(x) for x in Path(file).read_text().splitlines()]


def bound(proof):
    # Independent proof using the looser row of coefficients for both families.
    # Triangle inequalities on exact shear products and each rounding residual.
    for t in range(129):
        a=F(t,1024)
        b=F(int((2*a/(1+a*a))*16384+F(1,2)),16384)
        need(0<=a<=F(1,8) and 0<=b<=F(1,4) and abs(1-a*b)<=1 and
             abs(2*a-a*a*b)<=F(1,4),'Cayley')
    a=F(1,8)
    diag=1+a*a
    cross=2*a+a**3
    roundoff=((1+a)*(1+2*a)+1+a+1)/2
    need(roundoff<2,'rounding expansion')
    largest=max(abs(int(s)) for s in Path('../lifts/cycle.inc').read_text().split(',') if s.strip())
    step=(F(2)+largest*F(128*256,16384)+127*32*128)/(2**23)
    need(float(step)==proof['increment'],'step')
    allc=F(19,32)
    carries=F(1,512)
    domain=read('../response/domain.json')['matrices']
    need(max(F(k['max_abs']) for k in domain.values())==allc,'maxima')
    for j in range(3):
        carries,allc=diag*carries+cross*allc+step,(diag+cross)*allc+step
        need(allc<2 and carries+F(1,2**24)<(1 if j else F(1,4)),'range')
        need(proof['bounds'][1]['steps'][j]==[float(allc),float(carries)],'proof ledger')
    return dict(all=float(allc),fractional=float(carries))


def adverse(v):
    old=read('../stress/trials.json')
    need(v['fixed']==old['ops'] and v['chains']==dict(moderate=list('ABC'),extreme=['upper','lower','limit']),'same controls')
    initial={(r['site'],r['sign'],r['member']):r for r in old['trials'] if r['mode']==3}
    by={}
    for report,b in zip(v['trials'],[7,3,1],strict=True):
        s=report['code']
        need(s['b']==b and s['limit']==2**(1-b) and s['source']==32768 and s['nonzero_center']<=16384,'range')
        need(s['swaps']==2*(110-b)*128+1 and s['cliff']==35*((1<<b)+2),'counts')
        need(s['cliff']>s['pass_cliff']>s['ties']>0,'edges')
        need(len(bytes.fromhex(report['bank']['refused']))==32 and report['bank']['bits']==b,'veto')
        ns=report['trials']
        keys=[(r['site'],r['sign'],r['member']) for r in ns]
        need(len(set(keys))==len(keys)==12 and set(keys)==set(initial),'all roles')
        for p,r in zip(keys,ns):
            need(r['bits']==b and r['maximum']>1<<17 and r['distinct']>0,'maximum displacement')
            need(set(r['each'])==set(v['fixed']) and r['each']['minus'][3]>0 and r['each']['plus'][3]>0,'directions')
            for op,h in list(r['each'].items())+[('worst',r['worst'])]:
                worst=op=='worst'
                need(h[0]+h[1]==(26624 if worst else 32768) and 0<=h[2]<=min(h[0],26624),'trial counts')
                need(0<=max(h[3],h[4])<=h[0] and len(bytes.fromhex(h[5]))==32,'flags')
                need(0<=h[7]<=h[6] and math.isfinite(h[6]),'error')
                if b==7:
                    q=initial[p]
                    prior=q['worst'] if worst else q['each'][op]
                    need(h[:6]==prior and q['worst_max']==r['maximum'],'old extreme')
                else:need(h[2]==26624,'range prediction')
            for k,chain in r['chains'].items():
                need(len(chain)==5 and chain[3][:2]==chain[4][:2],'return')
                counts=[x[:2] for x in chain]
                need(all(0<=n<=m<=32768 and len(bytes.fromhex(d))==32 for m,n,d in chain),'chain sizes')
                need(all(x>=u and y>=w for (x,y),(u,w) in zip(counts,counts[1:])),'lost member')
                if k=='moderate' or b==1:need(chain[-1][1]==26624,'complete tiny trail')
                if b==7 and k=='moderate':
                    need([x[-1] for x in chain]==[initial[p]['stack'][j] for j in [0,1,2,3,5]],'stored chain')
        by[b]=dict(scalar=s,maximizers=sum(r['worst'][0] for r in ns),
                   max_error=max(r['worst'][7] for r in ns),crossings=sum(r['each']['plus'][3]+r['each']['minus'][3] for r in ns),
                   stacked={k:[sum(r['chains'][k][-1][j] for r in ns) for j in (0,1)] for k in v['chains']})
    return by


def full(rows,old):
    need(rows[0]==old[0] and len(rows)==4,'base and packet hashes')
    summary={}
    for b,r in zip([7,3,1],rows[1:],strict=True):
        root=r['root']
        sites=('11','17','23')
        req=['A','B','C','Q','AB','BA','ABC','BC']
        trail=[q for name in req for q in [name,'']]+['A','AB','ABC','BC','C','']
        log=r['log']
        need([a['state'] for a in log]==trail and r['bits']==b and root==old[0]['origin'],'schedule')
        hashes={'':root}
        previous=''
        for a in log:
            k=a['state']
            need(hashes.setdefault(k,a['sha'])==a['sha'] and len(bytes.fromhex(a['sha']))==32,'state digest')
            ops=len(k)+len(previous)
            for x,y in zip(k,previous):
                if x!=y:break
                ops-=2
            need(ops==a['operations'] and a['total'][:3]==[0,0,0] and
                 a['total']==[sum(z) for z in zip(*a['site'].values())],'three matrices')
            need(a['total'][4]==ops*2304*(3072 if 'Q' in (previous,k) else 2048)*3,'addressed')
            need(set(a['site'])==set(sites) and all(x>=0 for v in a['site'].values() for x in v),'sites')
            if k and not previous:
                for i in sites:
                    q=r['expected'][k][i]
                    need(q['changed']==a['site'][i][3] and len(bytes.fromhex(q['digest']))==32,'reference')
                    if b==7:
                        need(hashes[k]==old[-1]['singles'][k]['install']['sha'] and
                             q['digest']==old[-1]['singles'][k]['stats'][i]['digest'],'prior seven-bit deployment')
            previous=k
        need(hashes['AB']!=hashes['BA'] and log[-1]['sha']==root,'noncommuting')
        ans={}
        for name in ('A','Q'):
            cls=r['expected'][name]
            for i,m in cls.items():
                prior=old[1]['singles'][name]['stats'][i]
                need(m['old_skipped']==prior['skipped'] and
                     math.isclose(m['skipped_squared'],prior['loss']/2**46,rel_tol=1e-8) and
                     math.isclose(m['energy'],prior['energy']/2**46,rel_tol=1e-8),'existing comparator')
                need(all(math.isfinite(u) and u>=0 for j,u in m.items() if j!='digest'),'statistics')
                if b==7:need(math.isclose(m['squared'],old[-1]['singles'][name]['stats'][i]['loss']/2**46,rel_tol=1e-8),'prior norm')
            add=lambda k:sum(q[k] for q in cls.values())
            norm=lambda k:math.sqrt(add(k)/add('energy'))
            ans[name]=dict(relative=norm('squared'),old=norm('skipped_squared'),
                    max_entry=max(m['worst'] for m in cls.values()),old_eligible_changes=add('coarse_difference'),
                    unchanged=add('unchanged_despite_request'),offgrid=add('offgrid'),
                    better=norm('squared')<norm('skipped_squared') and add('coarse_difference')==0)
        summary[b]=dict(programs=ans,all_better=all(x['better'] for x in ans.values()),moves=len(log),root=root)
    return summary


if __name__=='__main__':
    report=read('trials.json')
    print(json.dumps(dict(bounds=bound(report['proof']),adverse=adverse(report),
                          real=full(lines('matrices.jsonl'),lines('../residues/observed.jsonl'))),indent=1,sort_keys=True))
