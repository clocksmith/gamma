"""Recovery only. Derive two disposable modules from the pinned source in a new directory."""
from pathlib import Path
import hashlib
import sys

def require(cond,msg):
    if not cond:raise ValueError(msg)


def derive(dst):
    code=Path('incremental.py').read_bytes()
    require(hashlib.sha256(code).hexdigest()=='cd4fabebf25df5089ce94b011de1bc5ce6ed33e13f2cbbe5effab30538bff577','cache pin')
    old=b'0<count<=12 and 0<maximum<=1024'
    require(code.count(old)==1,'count check')
    dst.mkdir(exist_ok=False)
    (dst/'incremental.py').write_bytes(code.replace(old,b'0<count<=16 and 0<maximum<=1024'))
    fit=Path('slot_calls/fit_calls.py').read_text()
    start=fit.index('    start,diagnostic=initial(')
    end=fit.index('    tic=NOW()\n    requests,_=prompts(',start)
    check="""    source=read(OUT/'opening.json')
    require_original=read(OUT/'reopened.json')
    need(all(source[k]==require_original[k] for k in ('whole','root','probes','inputs')) and
         source['parity']['checks']==require_original['parity']['checks'],'restart parity')
    for r in RANKS:
        key='r'+str(r)
        blob=(OUT/(key+'.bin')).read_bytes()
        meta=read(OUT/(key+'-fit.json'))
        need(meta['packet']==dict(bytes=len(blob),sha=digest(blob)) and len(meta['steps'])==96,'packet')
        need(rf.pack(rf.unpack(blob),r)==blob,'immutable')
    event('restored-fits',seconds=NOW()-begin)
"""
    fit=fit[:start]+check+fit[end:]
    require(fit.count("ps.record(OUT/'opening.json'")==1,'opening')
    fit=fit.replace("ps.record(OUT/'opening.json'","ps.record(OUT/'reopened.json'")
    require('train(m,rt,rows,rank,start,plan,model)\n        need(gs.anchors' not in fit,'fitting path')
    (dst/'evaluate_frozen.py').write_text(fit)


if __name__=='__main__':derive(Path(sys.argv[1]))
