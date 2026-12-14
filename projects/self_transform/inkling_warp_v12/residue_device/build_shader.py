"""Reuse the exact frozen Doppler session and integer lift. Only change the storage domain."""
from pathlib import Path
from hashlib import sha256

def read(name):return Path(name).read_text()
def sha(data):return sha256(data.encode()).hexdigest()
def exact(s,old,new):
    if s.count(old)!=1:raise ValueError('unexpected source '+old)
    return s.replace(old,new)

def shader(base,cells):
    if sha(base)!='589281463addc485b45eef9e534d037131c04c3ebe2ebb5d3970725a7b284501':raise ValueError('pinned kernel')
    s=exact(base,'fn code_byte(',cells+'\nfn code_byte(')
    s=exact(s,'var valid = 0u;','var residual: array<i32,4>;')
    a=s.index('        let mag = word&')
    b=s.index('    }\n    for (var z=',a)
    s=s[:a]+"""        let pair = split_word(word);
        if (pair.x == invalid_n) {
            if (!write_mode) { atomicOr(&problem,2u); }
            return;
        }
        q[k]=pair.x;
        residual[k]=pair.y;
"""+s[b:]
    s=exact(s,'            let both = (1u<<i)|(1u<<k);\n            if ((valid&both)!=both) { continue; }\n','')
    s=exact(s,'if ((abs(x)>=16777216 || abs(y)>=16777216))','if (!fits(x,residual[i]) || !fits(y,residual[k]))')
    s=exact(s,"""        if ((valid&(1u<<i))!=0u) {
            weights[origin+col(base,i)]=bitcast<u32>(f32(q[i])*(1.0/8388608.0));
        }""","""        weights[origin+col(base,i)]=join_word(q[i],residual[i]);""")
    return s

def write(directory):
    new=shader(read('center.wgsl'),read('cells.wgsl'))
    session=read('device12.mjs')
    if sha(session)!='d13f84dae36d4d7e30af5bcf5137483e280c3ada04675aa602a2aab54ee0faf3':raise ValueError('session pin')
    for old,b in [('./parse12.mjs','./program_gqa.mjs'),('rows*6','rows*8'),
                  ('a1860b256ce65ba8683bb1e43be21fc56a6a906fafa607363842a22f9fe7d844',sha(new))]:
        session=exact(session,old,b)
    (directory/'session.mjs').write_text(session)
    (directory/'gqa12.wgsl').write_text(new)

if __name__=='__main__':write(Path('.'))
