"""Boundary and direct-state tests for scalar and native arithmetic."""
import numpy as np
import writer as w
import direct as d
import group_ops as gs
import hashlib


def reject(f):
    try:f()
    except (ValueError,RuntimeError):return
    raise ValueError('accepted malformed command')


def test():
    api=w.native()
    raw=w.packets()
    expected=w.holder.load(w.HERE/'destinations.json')['packets']
    orig=w.authorize(raw,expected)
    reject(lambda:w.authorize((raw[0],raw[0],raw[2]),expected))
    reject(lambda:w.authorize((raw[0][:-1]+b'?',*raw[1:]),expected))
    wrong=orig.copy()
    wrong[0,18]=7
    u=np.arange(3072,dtype='<u2')
    older=u.copy()
    f=api.phase_test_row
    assert f(u,-17,0,0,wrong,0,1)==-1 and np.array_equal(u,older)
    assert f(u,-24,0,0,orig,0,1)==1 and np.array_equal(u,older)
    assert f(u,-13,0,0,orig,0,8)==-1 and np.array_equal(u,older)
    # Overflow in the first shear even if later terms would bring it back inside.
    wrong=orig.copy()
    wrong[0,16+388]=127
    u[0]=32767
    u[128]=32768
    old=u.copy()
    assert f(u,-18,0,0,wrong,0,1)==1 and np.array_equal(u,old)
    # Force a tiny crossing with a shift and check signed zero on the grid.
    wrong=orig.copy()
    wrong[0,16+4:16+1348]=0
    wrong[0,16+4+288]=1
    wrong[0,16+388+3]=-1
    u.fill(0);u[0]=1
    assert f(u,-23,0,0,wrong,0,1)==0 and u[0]==65533
    assert f(u,-23,0,0,wrong,1,0)==0 and u[0]==1 and np.count_nonzero(u)==1
    # Random and exact bin edges, each transition once from its canonical state.
    rng=np.random.default_rng(120023)
    book=[gs.decode(x) for x in raw]
    n=0
    hh=hashlib.sha256()
    for idx in range(33):
        site=idx%3
        r=(idx*725+23)%2304
        exp=(-23,-18,-17,-16,-15,-8)[idx%6]
        data=rng.integers(-6400,6401,3072,dtype='i8')
        data[:68]=np.arange(-34,34)*16
        lookup={'':data[None,:]}
        for m in d.ACTIVE[1:]:
            op=book['ABC'.index(m[-1])][site]
            lookup[m]=d.edit(lookup[m[:-1]],op,r,2.**(exp+23),[0,0])
            assert abs(lookup[m]).max()<32768
        for i,a in enumerate(w.STATES):
            for j,b in enumerate(w.STATES):
                src=lookup[a][0].astype('<u2')
                assert f(src,exp,r,site,orig,i,j)==0
                assert np.array_equal(src.view('<i2'),lookup[b][0]),(i,j,idx)
                hh.update(src)
                n+=1
    # Digest mismatch must permanently poison the writer.
    class Fault:
        def phase_change(self,*args):return 0
    guard=w.Owner.__new__(w.Owner)
    guard.w=guard.root=u
    guard.ptr=u.ctypes.data
    guard.api=Fault()
    guard.pos=0
    guard.menu=guard.sine=guard.mode=None
    guard.args=()
    guard.refs={1:bytes(128)}
    reject(lambda:guard.move(1))
    assert guard.pos is None
    reject(lambda:guard.move(2))
    print(n,'direct row comparisons',hh.hexdigest(),api.phase_lanes(),'lanes')


if __name__=='__main__':test()
