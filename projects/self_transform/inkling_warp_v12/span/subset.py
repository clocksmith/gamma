"""Read six pre-provisioned factor tensors to a private pipe, with exact file verification."""
import sys,os,hashlib
from pathlib import Path
import reader12 as reader
from reader12 import require,read


def send(folder):
    q=next(x for x in reader.pins() if x['label']=='hemlang')
    p=Path(folder)
    name=p/'hemlang.safetensors'
    with name.open('rb') as f:
        require(name.stat().st_size==q['size'] and hashlib.file_digest(f,'sha256').hexdigest()==q['sha'],'revision')
        f.seek(0)
        word=f.read(8)
        n=int.from_bytes(word,'little')
        require(0<n<4000000,'header')
        index,info=reader.describe((p/'hemlang.config').read_bytes(),word+f.read(n),q)
        require(info==read(Path('inventory.json').read_bytes())['hemlang'],'pin')
        for k in (11,17,23):
            data=index[(k,'self_attn.o_proj.linear.weight')]
            for (pos,shape),expect in zip(data,((32,3072),(2304,32)),strict=True):
                require(shape==expect,'layout')
                f.seek(pos)
                b=f.read(4*shape[0]*shape[1])
                require(len(b)==4*shape[0]*shape[1],'length')
                sys.stdout.buffer.write(b)


if __name__=='__main__':
    require(len(sys.argv)==2 and not sys.stdout.isatty(),'only to a pipe')
    send(sys.argv[1])
