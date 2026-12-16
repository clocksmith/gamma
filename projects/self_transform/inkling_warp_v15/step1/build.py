"""Generate a frozen all-expert worker from the published Doppler partition experiment."""
from hashlib import sha256
from pathlib import Path
import shutil
import sys

HERE=Path(__file__).resolve().parent
GPU=HERE.parent/'gpu'


def hexdigest(p):
    return sha256(p.read_bytes()).hexdigest()


def change(text,a,b):
    assert text.count(a)==1, a[:80]
    return text.replace(a,b)


def write(p,data):
    if p.exists():
        assert p.read_text()==data, p
    else:
        p.write_text(data)


def build(root):
    assert __debug__ and root.name=='doppler' and not (root/'.git').exists()
    # The paged loader and the 48-step loop are carried through unchanged.
    for fname in ('PAGED','PARTITION'):
        for line in (GPU/(fname+'.sha256')).read_text().splitlines():
            h,name=line.split()
            if name=='src/gpu/kernels/inkling-ops.js' and fname=='PAGED':
                continue
            if name in ('divide.mjs','partition.mjs'):
                assert hexdigest(GPU/name)==h
            elif name.startswith('src/') or name.startswith('part-') and name.endswith('.wgsl'):
                assert hexdigest(root/name)==h, name
    assert hexdigest(HERE/'bank.bin')=='185983deed5ef2078bf40d67b8f093a9035a500902f59240dec5d96d5e0d0847'
    write(root/'chat_state.mjs',(GPU/'warm-state.mjs').read_text()+'\n'+(GPU/'chat_history.mjs').read_text())
    assert hexdigest(root/'chat_state.mjs')=='5730fbc1552b6e2dffef4f7a65f9d0a8901bdaba7c04e3f14aa2d028f292860b'

    # A handle to the original shard replaces the second half of the in-memory
    # bank on the smaller peer. Read only whole, identified, original rows.
    src=(GPU/'divide.mjs').read_text()
    src=change(src,"import {readFileSync}", "import {readFileSync,openSync,readSync,closeSync}")
    src=change(src,'hash,guard,packet,expected){','''hash,guard,packet,expected,stream){
  const handles=[], scratch=Buffer.allocUnsafeSlow(5308416);
  function hostField(width){
    if(!stream)return Buffer.allocUnsafe(64*width);
    const map=emit(64,()=>[]);
    return {
      length:64*width,
      add(at,z,k,pos){
        const off=at%width;
        assert(z>0&&z+off<=width);
        map[Math.floor(at/width)].push({off,z,k,pos});
      },
      subarray(start,end){
        const row=Math.floor(start/width);
        assert(start<end&&end<=(row+1)*width);
        let n=0;
        for(const v of map[row]){
          const a=Math.max(start-row*width,v.off), b=Math.min(end-row*width,v.off+v.z);
          if(b<=a)continue;
          assert.equal(a,start-row*width+n);
          const length=b-a;
          assert.equal(readSync(handles[v.k],scratch,n,length,v.pos+a-v.off),length);
          n+=length;
        }
        assert.equal(n,end-start); return scratch.subarray(0,n);
      }
    };
  }''')
    src=change(src,'host.push(Buffer.allocUnsafe(64*width));','host.push(hostField(width));')
    src=change(src,'const b=readFileSync(resolve(root,shard.filename));',
               """if(stream)handles.push(openSync(resolve(root,shard.filename),'r'));
    const b=readFileSync(resolve(root,shard.filename));""")
    src=change(src,'assert.equal(b.copy(tier.host[j],at,pos,pos+z),z);',
               'if(stream)tier.host[j].add(at,z,k,pos);else assert.equal(b.copy(tier.host[j],at,pos,pos+z),z);')
    src=change(src,'stage.forEach(q=>q.destroy());','handles.forEach(fd=>closeSync(fd));stage.forEach(q=>q.destroy());')
    src=change(src,'  const stage=rows(0)',"""  assert.equal(original,'28a1a13c77b11535812f1cc952ece5912b21858bc8d218121d6a86bd3b9a2673');
  const stage=rows(0)""")
    write(root/'divide.mjs',src)
    part=change((GPU/'partition.mjs').read_text(),
         'queue.writeBuffer(bank.stage[j],dst*width,data.buffer,data.byteOffset+src*width,width);',
         '''const slice=data.subarray(src*width,(src+1)*width);
            queue.writeBuffer(bank.stage[j],dst*width,slice.buffer,slice.byteOffset,width);''')
    write(root/'partition.mjs',part)
    for name in ('rivals.mjs','study.mjs','bank.bin'):
        p=root/name
        if p.exists():
            assert hexdigest(p)==hexdigest(HERE/name)
        else:
            shutil.copyfile(HERE/name,p)
    # Pin all executable imports, shader sources, runtime options and input constants.
    sources=[p for p in (root/'src').rglob('*') if p.is_file()]
    sources.extend(root/n for n in ['chat_state.mjs','package.json','partition.mjs',
                   'divide.mjs','part-router.wgsl','part-mxfp8.wgsl','part-nvfp4.wgsl',
                   'bank.bin','rivals.mjs','study.mjs'])
    closure=''.join(hexdigest(p)+'  '+str(p.relative_to(root))+'\n' for p in sorted(sources))
    write(root/'closure.sha256',closure)
    print(hexdigest(root/'closure.sha256'),len(sources))


if __name__=='__main__':
    build(Path(sys.argv[1]).resolve())
