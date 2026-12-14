"""Generated input with BF16 significand, normal draws and explicit boundary words."""
from program12 import *
from test_grid import step,lib
import platform,resource,sys,json


def generated():
    x=np.random.default_rng(98710).standard_normal((H,W),dtype=np.float32)
    x*=.015
    x.view('u4')[:] &= np.uint32(0xffff0000)
    x.ravel()[:8]=[0.,-0.,1e-8,-1e-8,2.,-3.5,2**-23,2**-24]
    return x


def main():
    x=generated()
    rt=Runtime({17:x},lib)
    menu={k:encode([step(106+j,17,j,3,1)]) for j,k in enumerate('ABC')}
    outputs={'':rt.root}
    moves=[]
    for seq in ('B','','BC','','ABC','BC','B','','AB','BA','AB','B',''):
        info=rt.move([menu[k] for k in seq])
        require(outputs.setdefault(seq,rt.sha)==rt.sha,'reference state')
        moves.append(dict(goal=seq,**info))
    require(outputs['AB']!=outputs['BA'] and rt.sha==rt.root,'order')
    print(json.dumps(dict(machine=platform.machine(),python=sys.version,numpy=np.__version__,system=platform.system(),
                     peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,matrix_bytes=x.nbytes,
                     packet_bytes={k:len(v) for k,v in menu.items()},task='generated',states=outputs,
                     log=moves),indent=1))


if __name__=='__main__':main()
