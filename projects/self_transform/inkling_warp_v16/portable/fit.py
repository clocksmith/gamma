"""Learn in a process which has no access to the scored state rows or final labels."""
import argparse
import bz2
import json
import lzma
from pathlib import Path
import platform
import resource
import time
import zlib

import numpy as np
from compile_row import distill, head
from solve import teach
import scipy
from rows import (asset, build, authorize, digest, D, check,
                  EXACT, NATIVE, EXTERNAL, HEADER)

now=time.perf_counter_ns
COUNT=320
ROW_BYTES=2*6*D*4
MODES=('plain','cache','retrieve')
INPUTS=('c2022d211cfa192dfed4480ebd0fbfd4f9de709da19e660f1d110c323687987e',
        '909167cdca9ad3576d3df44f2e7c81ae32cfc113f0a4c1db5ff23626ec657e15',
        '62182c28b334b465711eff092ab1b56cf491c3274141f66f60218a40e30f5290')
ARMS=[('teacher',EXACT,16)]+[(key+str(b)+suffix,mode,b)
      for b in (4,8) for mode,key in ((NATIVE,'rev'),(EXTERNAL,'lora')) for suffix in ('nearest','fit')]


def packed(x):
    return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def queue(source):
    raw=source.read_bytes()
    data=json.loads(raw)
    check(digest(raw).hex()==INPUTS[MODES.index(data['mode'])] and len(data['feedback'])==COUNT)
    return data


def lossless(packet):
    """1 format byte plus the file. Original digest, identity and destination hashes included."""
    h=HEADER.size
    body=packet[h:-32]
    swapped=packet[:h]+body[::2]+body[1::2]+packet[-32:]
    trials={'raw':len(packet)}
    for label,buf in [('bytes',packet),('planes',swapped)]:
        for name,f in [('deflate',zlib),('xz',lzma),('bzip2',bz2)]:
            v=f.compress(buf)
            check(f.decompress(v)==buf)
            trials[name+'_'+label]=len(v)+1
    return trials


def learn(source,rows,raw,out):
    begin=now()
    data=queue(source)
    scale,no,yes=asset(raw.read_bytes())
    check(rows.stat().st_size==COUNT*ROW_BYTES)
    observations=np.memmap(rows,mode='r',dtype='<f4',shape=(COUNT,2,6,D))
    x=head(observations[:,:,5],scale)
    check(np.isfinite(x).all())
    feedback=data['feedback']
    out.mkdir(exist_ok=False)
    report={'source':digest(source.read_bytes()).hex(),'mode':data['mode'],
            'examples':len(feedback),'observations':digest(observations).hex(),
            'observations_bytes':int(observations.nbytes),'jobs':{},'model_input_bytes':int(x.nbytes),
            'scipy':scipy.__version__,'numpy':np.__version__,'platform':platform.system(),'machine':platform.machine()}
    ready=now()
    for job,key in sorted(data['jobs'].items()):
        started=now()
        at=[i for i in range(COUNT) if data['cases'][i]['job']==job]
        check(len(at)==16)
        X=x[at]
        profiles={k:[] for k,_,_ in ARMS}
        ledger=dict(teacher=[],files={},fits=[])
        report['jobs'][job]=ledger
        directions=[]
        for f in range(2):
            t=now()
            r=teach(X[:,f],[feedback[i][f] for i in at],yes,no)
            directions.append(r.delta)
            profiles['teacher'].append((r.row^yes).tobytes())
            ledger['teacher'].append(dict(active=r.active,energy=r.energy,steps=r.iterations,fit_ns=now()-t))
            for bits in (4,8):
                for kind,name in ((NATIVE,'rev'),(EXTERNAL,'lora')):
                    k=name+str(bits)
                    t=now()
                    nearest,refined,info=distill(X[:,f],yes,r.row,bits,kind)
                    elapsed=now()-t
                    ledger['fits'].append(dict(field=f,arm=k,ns=elapsed,**info))
                    profiles[k+'nearest'].append(nearest)
                    profiles[k+'fit'].append(refined)
        real=np.array(directions,dtype='<f8').tobytes()
        (out/(job+'.f64')).write_bytes(real)
        ledger['real']=digest(real).hex()
        for name,kind,bits in ARMS:
            t=now()
            content=build(yes,key,data['profile'],kind,bits,profiles[name])
            pin=digest(content)
            authorize(content,key,data['profile'],pin,yes)
            filename=job+'-'+name+'.bin'
            (out/filename).write_bytes(content)
            ledger['files'][name]={'bytes':len(content),'hash':pin.hex(),'emit_ns':now()-t}
        t=now()
        codec=lossless((out/(job+'-teacher.bin')).read_bytes())
        ledger.update(dense_bytes=codec,codecs_ns=now()-t,all_ns=now()-started)
        check(ledger['all_ns']<60e9)
    report.update(setup_ns=ready-begin,job_ns=now()-ready,wall_ns=now()-begin,
                  rss_native=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    sheet=packed(report)
    (out/'ledger.json').write_bytes(sheet)
    print(data['mode'],len(report['jobs']),'jobs',len(report['jobs'])*len(ARMS),'files',
          'worst job (s)',round(max(j['all_ns'] for j in report['jobs'].values())/1e9,3),
          'ledger',digest(sheet).hex())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ('source','observations','raw','out'):
        parser.add_argument(k,type=Path)
    args=parser.parse_args()
    learn(args.source,args.observations,args.raw,args.out)
