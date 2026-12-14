"""Generated checks on causal convolutions and attention, with unequal lengths and lane removal."""
import torch as t
from incremental import Cache,direct,dense_conv,need


def check():
    t.set_num_threads(1)
    t.manual_seed(1871)
    prompts=[1,7,12,139]
    test=Cache(4,144)
    full=[]
    table=t.randn(16,1024)*.125
    w1=t.randn(4,1024)
    w2=t.randn(1024,1,4)
    for j,len0 in enumerate(prompts):
        k,v=[t.randn(len0+4,8,128).repeat_interleave(3,1) for _ in range(2)]
        q=t.randn_like(k)
        bias=t.randn(len(q),24,16)
        sink=t.randn(len(q),24)
        x=t.randn(len(q),1024)
        dynamic=t.randn(len(q),8,4)
        full.append((q,k,v,bias,sink,x,dynamic))
        test.prefill(j,len0)
        test.mix(q[:len0],k[:len0],v[:len0],bias[:len0],table,sink[:len0])
        test.conv(x[:len0],w1,dynamic[:len0])
        test.conv(x[:len0],w2)
    worst=0.
    for tick,rows in enumerate(([0,1,2,3],[0,1,3],[1,3],[3])):
        live=[[a[:prompts[j]+tick+1] for a in full[j]] for j in rows]
        test.step(rows)
        q,k,v,b,s,x,d=[t.stack([a[-1] for a in group]) for group in zip(*live)]
        now=[test.mix(q,k,v,b,table,s),test.conv(x,w1,d),test.conv(x,w2)]
        for idx,(q,k,v,b,s,x,d) in enumerate(live):
            ref=[direct(q,k,v,b,table,s)[-1],dense_conv(x,w1,d)[-1],dense_conv(x,w2)[-1]]
            for a,y in zip(now,ref):
                worst=max(worst,float((a[idx]-y).abs().max()))
    need(worst<.00001,'incremental error')
    print('Max cached error',worst)


if __name__=='__main__':check()
