"""Use an integer site only while its registered program owns the matrix."""
import torch as t
import read_sites as rs
from multiply import reader,multiply
from product import SITES,require


class Reader(rs.Projection):
    def __init__(self,m,words):
        super().__init__(m,words)
        self.grid=reader()
        self.owners={}
        self.handler=None
        self.at=None

    @property
    def active(self):
        return self.handler is not None or super().active

    def activate(self,merged=False,factors=(),library=False):
        require(type(merged) is bool and not (merged and (factors or library)),'format')
        # One mutable owner exclusively. Never select FP16 for the grid.
        states=[v for v in self.owners.values() if v.state!='']
        if merged:
            require(len(states)==1 and states[0].ready and states[0].o.w is self.words and
                    states[0].o.pos is not None and states[0].o.pos>=0,'not in integer state')
        elif self.handler is None:require(not states,'unclaimed integer state')
        else:require(not factors and states==[self.handler],'release before movement')
        super().activate(False,factors,library)
        self.handler=states[0] if merged else None
        self.at=self.handler.o.pos if merged else None

    def read(self,x,i,name):
        if name!=rs.bp.O or i not in SITES or self.handler is None:
            return super().read(x,i,name)
        require(self.busy and not self.overlays and not self.m.active and not self.half and
                not self.pairs and not x.requires_grad and x.device.type=='cpu' and x.dtype==t.float32 and
                self.address==self.words.ctypes.data and self.handler.o.pos==self.at,'owner')
        self.calls.append(i)
        start=rs.now()
        a=x.contiguous()
        self.work=max(self.work,a.nbytes if a.data_ptr()!=x.data_ptr() else 0)
        idx=SITES.index(i)
        y=t.from_numpy(multiply(self.grid,self.words[idx],self.handler.o.e[idx],a.numpy()))
        self.trace.append((i,len(x),rs.now()-start))
        return y


def mount(serve):
    old=serve.read
    require(not old.active and not old.busy and old is serve.rt is serve.m.attention and not old.trace,'owner mount')
    new=Reader(serve.m,old.words)
    serve.m.attention=serve.read=serve.rt=new
    return new
