"""Exercise modular and numerical traces on artificial layers with the real dimensions."""
import torch as t
import json
from smoke_fit import generate
from test_pair_map import bits
import probe as a
import effects,finite,minor_check
import adjudicate as score

@t.no_grad()
def main():
    t.set_num_threads(2)
    t.manual_seed(965271)
    api,writer,(full,mini,labels)=generate()
    m=writer.live.m
    u,stored=a.p.row_factor(m.head)
    direction=u.double()*writer.live.scale[23].flatten()
    peak=(writer.live.scale[23].flatten().double()*2**38).long().numpy()
    base=a.scores(api,m,full,None)
    _,g=mini.scores(api,m,vjp=True)
    cert=finite.certificate(mini.key.numpy(),g.numpy(),u.numpy(),peak)
    assert minor_check.audit(cert,48,3072)==48
    h=effects.jac(mini.key,g,direction)
    profile,pinv=effects.profile(h)
    assert profile['rank']==48
    for arm in a.p.NAMES:
        prog=writer.packet(arm,bits())
        writer.move(prog)
        ref=dict(sha=a.p.digest(prog),scores=a.scores(api,m,full,None).tolist())
        writer.move(prog,True)
        result=a.test_arm(api,writer,full,mini,base,g,direction,h,pinv,arm,prog,ref)
        assert result['hidden']['relative_error']<1e-7
        score.values(json.loads(json.dumps(result,allow_nan=False)))
        result['finite']['max_abs']+=.01
        try:
            score.values(result)
        except ValueError:pass
        else:raise AssertionError('tamper detection')
    print('PASS full-size artificial tensors and altered residual')

if __name__=='__main__':main()
