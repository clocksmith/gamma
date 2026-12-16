"""Rebuild each small program from its source and check the first-order decision."""
from hashlib import sha256
import sys
from paths_report import parse,heading
from recount import require,RAW,logits,base
from half_code import SOURCES,energy,rows
from bits_code import MODES,GAINS,encode,decode


def report(first,rep=''):
    heading('Compressing both receiving visits')
    xs=[(RAW/n).read_bytes() for n in SOURCES]
    choices=[[k,p] for k in MODES for p in GAINS]
    packets=[encode(xs[0],*c) for c in choices]
    native=[]
    retained=[]
    for label,idx in ((first,[1]),(rep,[2,3])):
        if not label:break
        arms=['bits'+str(i) for i in idx]
        ev,one,s=parse(label,arms)
        study=one('study')
        require(study['sources']==[sha256(x).hexdigest() for x in xs] and study['candidates']==choices,'inputs')
        require(one('zero')['sha']==one('restored','choose')['sha']==logits and
                one('restored','choose')['model']==base,'reference')
        require(ev[-1]['seconds']<1200 and ev[-1]['peak_kib']<52*2**20,'resource')
        attempts=[r for r in ev if r['event']=='trial']
        if label==first:
            trials=attempts
            require([r['index'] for r in trials]==list(range(4)),'budget')
            for j,r in enumerate(trials):
                require(r['packet']==sha256(packets[j]).hexdigest() and
                        [r['mode'],r['rule']]==choices[j] and r['tokens']==163,'comparison')
            pick=min((r['loss'],r['index']) for r in trials)[1]
        else:require(not attempts,'no calibration')
        require(one('choice')['index']==pick and one('choice')['orders']==idx,'policy')
        for a,i in zip(arms,idx,strict=True):
            blob=(RAW/(label+'_'+a+'.bin')).read_bytes()
            r=one('active',a)
            require(encode(xs[i-1],*choices[pick])==blob and r['packet']==sha256(blob).hexdigest()
                    and r['size']==496 and r['energy']==energy(decode(blob)[0]),'bytes')
            require(one('closed',a)['calls']>48 and one('closed',a)['calls']%48==0,'visits')
            native.append(s[a][0])
            retained.append(r['kept'])
        if label==first:require(bool(rep)==(native[0]>=12 and retained[0]==15),'stop')
    print('\n| Index | Encoding | Scale | Table error % | Validation hits /163 | Loss |')
    print('|---:|---|---|---:|---:|---:|')
    y=[[v*1.5 for v in r] for r in rows(xs[0])]
    for r,p in zip(trials,packets,strict=True):
        delta=[[a-b for a,b in zip(u,v)] for u,v in zip(y,decode(p)[0])]
        print(f"| {r['index']} | {r['mode']} | {r['rule']} | {100*energy(delta)/energy(y):.3f}"
              f" | {r['hits']} | {r['loss']:.6f} |")
    ok=min(native)>=12 and max(native)-min(native)<=2 and min(retained)==15 and len(native)==3
    print(f"\nSelected index {pick}. Native {native}, kept {retained}. "
          f"Robust program {'qualified' if ok else 'failed'}.")


if __name__=='__main__':
    report(*sys.argv[1:])
