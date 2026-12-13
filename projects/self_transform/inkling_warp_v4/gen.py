from pathlib import Path
js=Path('shader.mjs').read_text().replace("edit.wgsl","compact.wgsl").replace("sign,write)","sign,write,kind=0)").replace("8*(rows+3072)*4","(rows+3072)*4").replace("bytes.writeUInt32LE(+write,8)","bytes.writeUInt32LE(2*kind+Number(write),8)")
Path('gpu.mjs').write_text(js)
wg=Path('edit.wgsl').read_text()
wg=wg[:wg.index('  var sum')] + '''  let k=cmd.rows+col;
  let sum=terms[row]*vec2f(terms[k],terms[k+1u]);
''' + wg[wg.index('  let delta'):]
wg=wg.replace('65535.0','4096.0').replace('let next=q+cmd.direction*vec2i(delta);','let next=transform(q,vec2i(delta),cmd.writeMode>>1u,cmd.direction);').replace('if(cmd.writeMode==0u)','if((cmd.writeMode&1u)==0u)')
Path('compact.wgsl').write_text(Path('maps.wgsl').read_text()+wg)
s=Path('profile.mjs').read_text()
s=s[:s.index('let passes=0,scoreMs')].replace("profile.mjs","dev.mjs").replace("shader.mjs","gpu.mjs").replace('const bytes=8*','const bytes=1*')
s=s.replace("const {encode,decode,frobenius}=await import('./packet.mjs');","const {unpack}=await import('./compact.mjs');")
s=s.replace("const requests=read('prompts.jsonl').toString().trim().split('\\n').map(JSON.parse);","").replace("assert(requests.length===56 && requests.every(p=>!('expected' in p)));","")
s=s[:s.index('const prev=')]+s[s.index('const preflight='):]
if Path('device.js').exists():
    s+=Path('device.js').read_text()
    for k in ('dev','blind'):
        if Path(k+'.js').exists():
            Path(k+'.mjs').write_text(s.replace('dev.mjs',k+'.mjs')+Path(k+'.js').read_text()+'\n}finally{await session?.close();await gpu.close()}\n')
if Path('blind.js').exists():
    path=Path('blind.mjs')
    b=path.read_text()
    b=b[:b.index('const support=')]+b[b.index('const preflight='):]
    path.write_text(b)
