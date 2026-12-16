"""Recover the two timing comparisons from the original fits."""
from hashlib import sha256
from half_code import SOURCES,ARMS,encode,decode,contrast
from offset_code import encode as full
from paths_report import heading,parse
from recount import RAW,require,base,logits
import sys


def report(first,repeat=''):
    source=[(RAW/f).read_bytes() for f in SOURCES]
    for i,ref in enumerate(('blend01_calibrated.bin','orders01_logit2.bin')):
        require(full(source[i],1.5,1.5)==(RAW/ref).read_bytes(),'initial gains')
    print('# Training order and depth on the same experts\n')
    print('| Orders | Second visit | Third visit | Difference |')
    print('|---|---:|---:|---:|')
    predicted=True
    for i,j in [(0,1),(0,2),(1,2)]:
        a,b=contrast(source[i],source[j])
        print(f'| {i+1}, {j+1} | {a:.6f} | {b:.6f} | {b-a:.6f} |')
        if j==2:predicted&=b-a>=.06
    print('\nThird-order prediction', 'met.' if predicted else 'missed.')
    print()
    heading('Native results')
    out={}
    for label,order in [(first,[1]),(repeat,[2,3])]:
        if not label:break
        names=[k+str(j) for j in order for k in ARMS]
        events,one,score=parse(label,names)
        require(one('study')['orders']==order and tuple(one('study')['arms'])==ARMS,'study')
        require(one('zero')['sha']==one('restored','zero')['sha']==logits
                and one('restored','zero')['model']==base,'zero')
        require([q['arm'] for q in events if q['event']=='closed']==names,'order')
        for j in order:
            time=0.
            for k in ARMS:
                name=k+str(j)
                x=one('active',name)
                blob=(RAW/(label+'_'+name+'.bin')).read_bytes()
                src=source[j-1]
                require(encode(src,k)==blob and x['bytes']==1604 and x['packet']==sha256(blob).hexdigest()
                        and x['source']==sha256(src).hexdigest() and x['gain']==decode(blob)[1],'representation')
                close=one('closed',name)
                require(close['calls']%48==0 and close['rows']>0 and close['peak_kib']<52*2**20,'run')
                time+=close['seconds']
                out[k,j]=score[name][0],x['kept']
            require(time<1200,'deadline')
        if label==first:
            require(bool(repeat)==(out['late',1][0]>=12 and out['late',1][1]==15),'conditional entry')
    if not repeat:
        print('\nFirst-order stop. No claim about later orders.')
        return
    native,facts=zip(*(out['late',j] for j in (1,2,3)))
    ok=min(native)>=12 and max(native)-min(native)<=2 and min(facts)==15
    print('\nThird visit at original strength', 'qualified.' if ok else 'failed.')
    good=ok
    for suffix in ('','Equal'):
        gap=[sum(out['late'+suffix,j][p]-out['early'+suffix,j][p] for j in (1,2,3)) for p in (0,1)]
        good&=gap[0]>=6 and gap[1]>=0
        print(f"\n{suffix or 'Original'} gain rule, late minus early mean {gap[0]/3:+.2f} native and {gap[1]/3:+.2f} facts.")
    print('\nLate-specific test', 'passed.' if good else 'failed.')


if __name__=='__main__':
    report(*sys.argv[1:])
