"""Eight disjoint planes over the same sixteen heads. All third siblings remain fixed."""
def paired(cross=False):
    return tuple(((3*g)*128+d,(3*(g^int(cross))+1)*128+d) for g in range(8) for d in range(128))


def check():
    s,c=paired(),paired(True)
    untouched={384*g+256+d for g in range(8) for d in range(128)}
    for p in (s,c):
        if len(p)!=1024 or {v for xy in p for v in xy}!=set(range(3072))-untouched:raise ValueError('coverage')
        if any(a%128!=b%128 or (a//384==b//384)!=(p is s) for a,b in p):raise ValueError('group')
    return len(s),len(untouched)


if __name__=='__main__':print(check())
