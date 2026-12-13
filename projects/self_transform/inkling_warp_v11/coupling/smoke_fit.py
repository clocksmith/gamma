"""Complete-size artificial arrays and response code. No Inkling data or timing claim."""
from pathlib import Path
from types import SimpleNamespace
import tempfile,sys,json
import torch as t
import train_five as u
import pair_map as p
import window as w
from test_pair_map import fixture

def mix(xs,q):
    z=t.stack(xs,1)
    return (t.bmm((z@q).softmax(dim=1).transpose(1,2),z).squeeze(1),)

class Record:
    def __init__(self,count):
        self.ends=(t.arange(count)*7+6).tolist()
        self.ids=list(range(7*count))
        self.prev=[]
        for i in range(4):
            index=t.arange(count*7)
            self.prev.append(((index-i).clamp_min(0),(index%7>=i).float()[:,None]))
    def conv(self,x,v):
        y=x
        for j,(idx,mask) in enumerate(self.prev):y=y+x.index_select(0,idx)*(v[:,0,3-j]*mask)
        return y/5**.5

def generate():
    api=SimpleNamespace(mix=mix,rms=lambda z:z*t.rsqrt(z.square().mean(-1,keepdim=True)+1e-6))
    live=fixture()
    m=live.m
    m.head=(m.head/1024).contiguous()
    h=p.H
    m.layers[23].update({'post_attention_convolution.conv1d.weight':t.randn(h,1,4)*.2,
          'post_mlp_convolution.conv1d.weight':t.randn(h,1,4)*.2,
          'post_attention_layernorm.weight':t.randn(h),'mlp_input.query':t.randn(h,1)/48})
    m.d['model.final_input.query']=t.randn(h,1)/48
    m.d['model.norm.weight']=t.randn(h)
    m.moe=lambda a,*xs:t.sin(a)
    full=[w.Full(Record(n),t.randn(n*7,p.W),t.randn(n*7,h),tuple(t.randn(n*7,h) for _ in range(3))) for n in [12]*4]
    mini=w.join([x.subset() for x in full])
    y=t.tensor([1,-1]*24)
    return api,p.Writer(live),(full,mini,y)

@t.no_grad()
def run():
    t.manual_seed(7447)
    t.set_num_threads(2)
    api,writer,batch=generate()
    initial=writer.base
    m=writer.live.m
    with tempfile.TemporaryDirectory() as folder:
        dest=Path(folder)
        def event(label,**extra):
            events.append((label,extra))
            json.dumps(extra,allow_nan=False)
        for arm in u.ALL:
            events=[]
            sha=u.fit(api,writer,batch,arm,dest,event)
            packet=(dest/(arm+'.bin')).read_bytes()
            assert p.digest(packet)==sha
            assert [e for e,_ in events]==['step']*25+['endpoint']
            expected=t.tensor(events[-1][1]['scores'])
            if arm in p.NAMES:
                writer.move(packet)
                z=u.scores(api,m,batch[0],None)
                assert t.equal(z,expected)
                writer.move(packet,True)
                assert writer.live.roots()==initial
                if arm=='translation':
                    ab=u.counterpart(writer,packet)
                    w.compare(z,u.scores(api,m,batch[0],ab))
            else:
                assert t.equal(u.scores(api,m,batch[0],u.read_factors(packet,arm)),expected)
            print('synthetic fit / reload / parity',arm,len(packet),flush=True)

if __name__=='__main__':run()
