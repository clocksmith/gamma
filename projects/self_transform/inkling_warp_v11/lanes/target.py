"""Independent targets from the undeployed checkpoint and the as-selected files. No live kernels."""
from contract import *
from calibrate import read as read_rows
import resource,time

def project(words,packets):
    # BF16 expansion from the actual storage words. Check the original field explicitly.
    check(np.all(((words.astype('uint32')//4096)%8)==3),'not constant')
    check(words.shape==(K,D) and words.dtype==np.uint16,'dimensions')
    mags=(words&32767)
    def expand(w):return (w.astype('<u4')*65536).view('<f4')
    body=[np.frombuffer(b,dtype='u1',offset=64) for b in packets]
    bits=[np.unpackbits(x,bitorder='little').reshape(K,D) for x in body]
    a=expand(words^(bits[0].astype('<u2')*32768))
    ix=F.decode(LOCAL,packets[B])
    code=F.fold(words)+8192*F.BANK[ix].reshape(K,D)
    check(F.supported(code),'original FQ01 must fit')
    b=code.astype('float32')*(2.**-17)
    c=1.-2*bits[2].astype('float32')
    dec=[sha(expand(words)),sha(a),sha(b),sha(c)]
    states={}
    for layout in KINDS:
        roots=[]
        for m in range(8):
            if not m:w=words
            elif layout=='lanes':
                # Form every candidate from scratch, flipping masks in one combined word.
                w=words.copy()
                composite=sum(x.astype('<u4')*(1<<(12+i)) for i,x in enumerate(bits) if m&(1<<i))
                w=np.bitwise_xor(words,composite).astype('<u2')
            else:
                # 13 constant-free bytes per group of 8 words, followed by three payload bytes.
                w=np.zeros((D*K//8,16),'u1')
                w[:,:8]=(words%256).reshape(-1,8)
                mid=((words>>8)%16).reshape(-1,8)
                w[:,8:12]=mid[:,0::2]+16*mid[:,1::2]
                w[:,12]=np.packbits(words>=32768,bitorder='little')
                for f in range(3):
                    if m&(1<<f):w[:,13+f]=body[f]
            roots.append(sha(w))
        check(len(set(roots))==8,'degenerate menu')
        states[layout]=roots
    return dict(words=words.size,magnitude=[int(mags.min()),int(mags.max())],states=states,readouts=dec,
                body=[sha(x) for x in body],packets=[sha(x) for x in packets])

if __name__=='__main__':
    when=time.monotonic()
    files,pins=selected()
    words=read_rows(Path(os.environ['MODEL']))
    check(sha(words)==LOCAL,'wrong words')
    record=project(words,[p.read_bytes() for p in files])
    check(record['packets']==pins,'selection')
    record.update(seconds=time.monotonic()-when,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    print(json.dumps(record,indent=2))
