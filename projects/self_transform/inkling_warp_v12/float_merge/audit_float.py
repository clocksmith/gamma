"""Independent reference. No call to control.py, recovery.h or the recorded runner."""
from __future__ import annotations
import hashlib,json,sys
from pathlib import Path


def need(b,why):
    if not b: raise ValueError(why)


def audit(data,ref,finite):
    need(data['root']==ref['sha'] and data['tile']==96,'source')
    need(finite['exposures']==32514*2536==finite['words']*finite['shifts'] and
         finite['no_write']==5 and len(set(finite['states']))==9,'finite')
    tags=[''.join(a for i,a in enumerate('HCVD') if 1<<i&m) for m in range(1,16)]
    n=2304*3072
    need(set(data['states'])==set(tags),'powerset')
    out=[]
    for tag in tags:
        sites=data['states'][tag]
        need(set(sites)=={'11','17','23'},'sites')
        row=dict(state=tag)
        for site,r in sites.items():
            need(r['count']==r['restored']==n and r['word_sha']==ref['matrices'][site]['word_sha'],'root parity')
            need(0<=r['snap']==r['repaired']<=r['raw']<=r['changed']<=n,'counts')
            need(0<=r['ambiguity']<=n and r['side_bytes']==(r['side_bits']+7)//8,'length')
            need(r['ambiguity']<=r['side_bits']<=15*r['ambiguity'] and
                 (r['largest']>=2)==bool(r['ambiguity']),'stream')
            need((r['hashes']['ordinary']==r['hashes']['local'])==(r['snap']==0)==(r['repair_ss']==0),'hash')
            for k in ('grid','repair'):
                need(r[k+'_max']**2<=r[k+'_ss']<=n*r[k+'_max']**2,'errors')
        for k in ('raw','snap','restored','ambiguity','changed','side_bits','delta_ss','repair_ss','grid_ss'):
            row[k]=sum(t[k] for t in sites.values())
        row['recovery_B']=sum(t['side_bytes']+(8 if t['side_bits'] else 0) for t in sites.values())
        row['repair_max']=max(t['repair_max'] for t in sites.values())
        row['repair_ppm']=1e6*row['snap']/(n*3)
        row['sites']=sum(t['snap']>0 for t in sites.values())
        row['fidelity']=row['repair_ss']<row['grid_ss'] and row['repair_ppm']<=1
        out.append(row)
    result={k:sum(r[k] for r in out) for k in
            ('raw','snap','restored','ambiguity','changed','side_bits','sites')}
    return dict(**result,states_requiring_repair=sum(r['snap']>0 for r in out),
                largest_recovery_B=max(r['recovery_B'] for r in out),
                arithmetic_only=all(r['fidelity'] for r in out) and result['snap']>0,
                rows=out)


def independent(data):
    """Derive every merged hash on smaller tiles. BF16 rounding via retained-bit bias."""
    import numpy as np
    factors={}
    for s in Path('PLAN.md').read_text().splitlines():
        if not s.startswith('| '): continue
        z=[t.strip() for t in s.split('|')]
        if z[1] not in ('H','C','V','D'):continue
        buf=(Path('..')/z[2]).read_bytes()
        need(hashlib.sha256(buf).hexdigest()==z[3],'factor')
        factors[z[1]]=np.frombuffer(buf[16:-32],'<f4').reshape(3,21504)
    seen=0
    for matrix,site in enumerate(('11','17','23')):
        entries={tag:{kind:hashlib.sha256() for kind in ('ordinary','local')} for tag in data['states']}
        source=hashlib.sha256()
        for start in range(0,2304,48):
            bf=np.frombuffer(sys.stdin.buffer.read(48*3072*2),'<u2').reshape(48,3072)
            x=(bf.astype('<u4')*65536).view('<f4')
            source.update(x.tobytes())
            updates={}
            for tag,layer in factors.items():
                a=layer[matrix,:12288].reshape(4,3072)
                b=layer[matrix,12288:].reshape(2304,4)
                f=np.zeros_like(x)
                for j in range(4):
                    f=np.add(f,np.outer(b[start:start+48,j],a[j]))
                updates[tag]=f
            for state,h in entries.items():
                d=np.zeros_like(x)
                for tag in state:d=np.add(d,updates[tag])
                y=np.where(d==0,x,x+d)
                h['ordinary'].update(y.tobytes())
                w=np.where(d==0,y,y-d).view('<u4')
                bad=(((w+32767+((w>>16)&1))>>16)!=bf)
                if bad.any():
                    seen+=int(bad.sum())
                    # Work in FP64 with independently computed exponent, bias and sign.
                    offset=d[bad].astype('d')
                    exponent=np.maximum(-64,np.frexp(offset)[1]-1)
                    unit=np.exp2(exponent-22.)
                    code=(exponent+114)*128-1-(bf[bad]&32767).astype(int)
                    direction=np.where(np.signbit(x[bad]),-1,1)
                    y[bad]=unit*(np.rint(offset/unit)+direction*(514+4*code))
                h['local'].update(y.tobytes())
        for tag,h in entries.items():
            r=data['states'][tag][site]
            need(r['word_sha']==source.hexdigest(),'source digest')
            need({k:v.hexdigest() for k,v in h.items()}==r['hashes'],'independent key '+tag+site)
    need(not sys.stdin.buffer.read(1),'trailing input')
    return dict(digest_count=90,changed_destinations=seen,reference='independent 48-row FP64 offsets')


def read(name):return json.loads(Path(name).read_text())


if __name__=='__main__':
    full=read('measured.json')
    a=audit(full,read('../response/domain.json'),read('finite.json'))
    if sys.argv[1:]==['--stream']:
        x=independent(full)
        need(x['changed_destinations']==a['snap'],'failure total')
        print(json.dumps(x,sort_keys=True))
    else:
        need(sys.argv[1:]==[],'usage')
        print(json.dumps(a,sort_keys=True,indent=1))
