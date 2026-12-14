"""Independent arithmetic with Python integers, no array code or trainer imports."""
import hashlib,struct,math

def check(codes,cert):
    p=cert["modulus"]
    if p!=65521 or any(p%k==0 for k in range(2,math.isqrt(p)+1)):raise ValueError("field")
    i,j=cert["rows"],cert["columns"]
    n=cert["rank"]
    if not 0<=n<=128 or any(len(s)!=n or len(set(s))!=n or not all(0<=u<128 for u in s)
                            for s in (i,j)):raise ValueError("witness")
    a=[[int(codes[x][y])%p for y in j] for x in i]
    raw=b"".join(struct.pack("<H",q) for row in a for q in row)
    if hashlib.sha256(raw).hexdigest()!=cert["residue_sha"]:raise ValueError("digest")
    # Transpose for a second elimination. Search pivots only inside the proposed minor.
    a=[list(c) for c in zip(*a)]
    result=1
    while a:
        idx=next((k for k,row in enumerate(a) if row[0]),None)
        if idx is None:raise ValueError("singular")
        b=a.pop(idx)
        result=(-1 if idx%2 else 1)*b[0]*result%p
        inverse=pow(b[0],p-2,p)
        sub=[]
        for row in a:
            factor=row[0]*inverse%p
            sub.append([(v-factor*w)%p for v,w in zip(row[1:],b[1:],strict=True)])
        a=sub
    if result!=cert["det"] or not result:raise ValueError("determinant")
    return n
