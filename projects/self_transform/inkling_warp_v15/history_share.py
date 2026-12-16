"""Read the same earlier core KV twice, with distinct later writes for the last visit."""
import torch as t


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def expand(cache,tail,compact=True):
    """Consume a sealed two-visit history. Make its owner responsible for 48 future steps."""
    from incremental import Cache
    require(cache.tree is None and cache.select is None and len(cache.kv)==36
            and len(cache.history)==144 and 0<tail<cache.limit,'two-visit state')
    require(cache.length.max().item()+tail==cache.limit,'capacity')
    source=[*range(30),*range(18,30),*range(30,36)]
    require(len(source)==48,'schedule')

    class Split(Cache):
        def bytes(self):
            return super().bytes()+self.edge.nbytes

        def mix(self,q,k,v,bias,proj,sink):
            slot=self.k
            if slot<30 or slot>=42:
                return super().mix(q,k,v,bias,proj,sink)
            self.k+=1
            h=self.current
            n=len(q)
            lane=self.live
            offsets=self.pos-self.edge[lane]
            buf=self.kv[slot]
            buf[0,lane,:,offsets]=k[:,::3]
            buf[1,lane,:,offsets]=v[:,::3]
            # Advanced indexing gathers a separate temporary as in incremental.Cache.
            src=self.kv[slot-12]
            old=src[:,lane,:,:h]
            require(old.data_ptr()!=src.data_ptr(),'alias')
            for row,index in enumerate(lane.tolist()):
                start=int(self.edge[index])
                m=int(self.pos[row])+1-start
                require(0<m<=tail,'suffix')
                old[:,row,:,start:start+m].copy_(buf[:,index,:,:m])
            scores=(q.view(n,8,3,128)@old[0].transpose(-1,-2)).view(n,24,h)/128**.5
            scores+=t.einsum("thd,dts->ths",bias,proj[:,self.distance.clamp(min=0)])
            scores.masked_fill_((self.distance<0)[:,None,:],-t.inf)
            prob=t.cat([scores,sink.unsqueeze(-1)],2).softmax(2)[:,:,:h]
            return (prob.reshape(n,8,3,h)@old[1]).reshape(n,3072)

    cls=Split if compact else Cache
    new=cls(cache.n,cache.limit)
    new.length.copy_(cache.length)
    if compact:
        new.edge=cache.length.clone()
    for dst,src in enumerate(source):
        duplicate=30<=dst<42
        old=cache.kv[src]
        if not duplicate:
            new.kv[dst]=old
        elif compact:
            new.kv[dst]=old.new_zeros((2,cache.n,8,tail,128))
        else:
            new.kv[dst]=old.clone()
        for j in range(4):
            a=cache.history[4*src+j]
            new.history[4*dst+j]=a.clone() if duplicate else a
    require(len({x.data_ptr() for x in new.history.values()})==192,'aliased convolution')
    return new


def check_layout():
    """Compare shared and independently copied storage on unequal prefixes and closing lanes."""
    from incremental import Cache
    rng=t.Generator().manual_seed(152061)
    def rand(*shape):
        return t.randn(*shape,generator=rng)
    c=Cache(3,11)
    c.length[:]=t.tensor([4,7,5])
    c.tree=None
    for j in range(36):
        c.kv[j]=rand(2,3,8,11,128)
        for i,k in enumerate(c.length.tolist()):
            c.kv[j][:,i,:,k:]=0
        for i in range(4):
            c.history[4*j+i]=rand(3,3,12)
    import copy
    short=expand(c,4,True)
    full=expand(copy.deepcopy(c),4,False)
    expected=12*2*3*8*7*128*4-8*3
    require(full.bytes()-short.bytes()==expected,'size')
    tests=0
    for lanes in ([0,1,2],[0,1,2],[1,2],[1]):
        for b in (short,full):
            b.step(lanes)
        n=len(lanes)
        for slot in range(48):
            args=[rand(n,24,128) for _ in range(3)]+[rand(n,24,3),rand(3,11),rand(n,24)]
            require(t.equal(short.mix(*args),full.mix(*args)),'attention mismatch')
            for j in range(4):
                x,w=rand(n,12),rand(12,1,4)
                require(t.equal(short.conv(x,w),full.conv(x,w)),'conv mismatch')
            tests+=1
        short.verify()
        full.verify()
    return dict(blocks=tests,conv=4*tests,bytes_saved=expected)
