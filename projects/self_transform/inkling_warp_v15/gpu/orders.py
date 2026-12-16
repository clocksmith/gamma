"""Verify compact outer expert choices against the original GPU readbacks."""
from hashlib import sha256


def orders(root,event):
    h=event['choicesFile']
    if not isinstance(h,str) or len(h)!=64 or not set(h)<=set('0123456789abcdef'):
        raise ValueError('file hash')
    arm=event['arm']
    if not arm.isalnum():
        raise ValueError('invalid arm')
    raw=(root/(arm+'-'+h+'.choices')).read_bytes()
    if sha256(raw).hexdigest()!=h:
        raise ValueError('digest')
    expected=event['page']
    blocks=[]
    i=0
    full=sha256()
    for k in range(expected['outer']):
        n=int.from_bytes(raw[i:i+2],'little')
        u=raw[i+2:i+2+n]
        i+=2+n
        if len(u)!=n or not 8<=n<=8192 or n%8 or max(u)>127:
            raise ValueError('selection')
        if any(len(set(u[t:t+8]))<8 for t in range(0,n,8)):
            raise ValueError('nonunique')
        if k%12 and n!=len(blocks[-1]):
            raise ValueError('token count')
        words=bytearray(4*n)
        words[::4]=u
        full.update(words)
        blocks.append(u)
    if (i!=len(raw) or full.hexdigest()!=expected['orders']
            or len(blocks)%12 or sum(map(len,blocks))!=8*expected['rows']
            or sum(len(set(b)) for b in blocks)!=expected['experts']):
        raise ValueError('readback mismatch')
    return blocks
