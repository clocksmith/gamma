"""Compare new packets and old traces without a checkpoint or torch."""
from hashlib import sha256
import json
import math
import struct
import sys
from recount import RAW,require
from signals_report import load

METHODS=('sign','spread','walsh','random','entries','hadamard')
CONTRASTS=('prompt','mismatch','pairing')


def fraction(r,key):
    parts=r[key]
    require(len(parts)==3 and all(p['den']>=0 and p['err']>=0 for p in parts),'response')
    return 100*(1-sum(p['err'] for p in parts)/sum(p['den'] for p in parts))


def validate(p,m):
    require(sha256(p[:-32]).digest()==p[-32:],'integrity')
    i=METHODS.index(m)
    tag,k,count,n=struct.unpack_from('<4sBBH',p)
    if i<4:
        require((tag,k,count,n,len(p))==(b'SD15',i,3,48,15976),'shape')
        start=8
        for h in (3072,1024,1024):
            start+=3*h
            require(all(map(math.isfinite,struct.unpack_from('<48f',p,start))),'scales')
            start+=192
        require(start==len(p)-32,'length')
    else:
        require((tag,k,count,n,len(p))==(b'SS15',i-4,3,3187,15975),'addresses')
        end=-1
        for s in range(8,len(p)-32,5):
            x=int.from_bytes(p[s:s+3],'little')
            require(end<x<245760 and math.isfinite(struct.unpack_from('<e',p,s+3)[0]),'sparse')
            end=x


def report(label):
    old=[json.loads(l) for l in (RAW/'cue01.jsonl').read_text().splitlines()]
    one=load(label,1)
    require([r['event'] for r in old]==['runtime','loaded','open']+['trace']*4+['bound']*3,'failure')
    require(one('complete')['seconds']<1200,'time')
    for r in old[3:7]:require(r==one('trace',kind=r['kind']),'prior trace')
    for r in old[7:]:
        other=one('bound',family=r['family'],comparison=r['comparison'])
        require(all(v==other[k] or isinstance(v,float) and math.isclose(v,other[k],abs_tol=1.e-9,rel_tol=1.e-9)
                    for k,v in r.items()),'prior oracle')
    print('# One bit per coordinate or one number per selected entry?\n')
    print('Percent squared error reduction. Prompt column uses the same second half of the intact-versus-bare '
          'contrast even when the directions came from a different contrast.\n')
    print('| Contrast | Code | Bytes | First 8 | Other 8 | Prompt | Q | K | V |')
    print('|---|---|---:|---:|---:|---:|---:|---:|---:|')
    v={}
    for c in CONTRASTS:
        for m in ('mean',*METHODS):
            r=one('fit',contrast=c,method=m)
            require(r['seconds']>0,'time')
            pred='–'
            if m=='mean':require(r['size']==983040,'dense')
            else:
                p=(RAW/(label+'_'+c+'_'+m+'.bin')).read_bytes()
                validate(p,m)
                require(len(p)==r['size'] and sha256(p).hexdigest()==r['packet'],'packet')
                pred=f"{fraction(r,'prompt'):.3f}"
                if c=='prompt':require(r['test']==r['prompt'],'prompt')
                for f,w in zip('QKV',r['prompt'],strict=True):
                    require(w['den']==one('bound',family=f,comparison='prompt')['den'],'prompt mass')
            portions=[]
            for f,w in zip('QKV',r['test'],strict=True):
                bound=one('bound',family=f,comparison=c)
                require(w['den']==bound['den'],'shape')
                if m in METHODS[:4]:
                    require(w['den']-w['err']<=bound['site_ceiling']+1.e-5,'site ceiling')
                portions.append(100*(1-w['err']/w['den']))
            v[c,m]=fraction(r,'test')
            print(f"| {c} | {m} | {r['size']:,} | {fraction(r,'train'):.3f} | {v[c,m]:.3f} | {pred} | "
                  +' | '.join(f'{q:.3f}' for q in portions)+' |')
    c='pairing'
    x=v[c,'spread']
    y=max(v[c,m] for m in METHODS if m!='spread')
    delta=v['prompt','spread']-fraction(one('fit',contrast='mismatch',method='spread'),'prompt')
    print(f"\nPairing reduction {x:.3f}%. Difference from best other compact code {x-y:+.3f} points. "
          f"Matching associations on the whole prompt contrast {delta:+.3f} points.")
    ok=x>=25 and x-y>=5 and delta>=5
    print('Advance the spread hypothesis.' if ok else 'Stop the spread hypothesis.')


if __name__=='__main__':
    report(sys.argv[1])
