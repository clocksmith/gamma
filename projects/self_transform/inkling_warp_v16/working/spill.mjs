// Private to one running scheduler. Only the small approved lessons can travel.
// Adding this helper to pages.mjs keeps the views and live slot checks internal.
import {readFileSync,openSync, unlinkSync, closeSync, readSync, writeSync, fdatasyncSync, fstatSync} from 'node:fs';
import {randomUUID} from 'node:crypto';
import {join} from 'node:path';

function temporary(directory){
  const name=join(directory,randomUUID()+'.pages');
  const fd=openSync(name,'wx+',0o600);
  try{
    unlinkSync(name);
    assert.equal(fstatSync(fd).nlink,0);
    return fd;
  }catch(e){closeSync(fd);throw e;}
}
function transfer(fn,fd,buffer,begin,size,position){
  assert(integral(position)&&integral(size)&&integral(begin)&&begin+size<=buffer.length);
  for(let i=0;i<size;){
    const n=fn(fd,buffer,begin+i,size-i,position+i);
    if(!(n>0&&n<=size-i))throw Error('Incomplete history I/O');
    i+=n;
  }
}

function usage(){
  const v=readFileSync('/proc/self/io','utf8');
  const table=Object.fromEntries(v.trim().split('\n').map(x=>x.trim().split(/:\s*/)));
  const m=readFileSync('/proc/meminfo','utf8');
  return {physicalRead:Number(table.read_bytes),physicalWrite:Number(table.write_bytes),
    cached:Number(/^Cached:\s+(\d+)/m.exec(m)[1])*1024,dirty:Number(/^Dirty:\s+(\d+)/m.exec(m)[1])*1024};
}

function shelfFile({parent,directory,materialize,source,idle,specs,validate,
                    maxTokens=1024,open=temporary}){
  assert(process.platform!=='win32'&&typeof directory==='string');
  assert(integral(maxTokens)&&maxTokens>0&&maxTokens<=1024);
  const upper=specs.length*2;
  const step=specs.reduce((n,l)=>{
    if(l.layout==='ring')assert(l.capacityTokens>=maxTokens);
    return n+2*l.bytesPerToken;
  },0);
  const aux=parent.size-parent.history;
  // One reusable image. No view into it survives across two loads.
  let buffer=Buffer.allocUnsafeSlow(maxTokens*step+aux);
  const tasks=new Map();
  const totals={read:0,written:0,reads:0,writes:0,resident:0,peak:0,files:0,peakFiles:0,
    readMs:0,writeMs:0,verifyMs:0,segments:0,idBytes:0,peakIdBytes:0,
    scratch:buffer.length,maxSegment:0,flushMs:0,peakWriteScratch:0};
  const valid=job=>typeof job==='string'&&/^[a-z][a-z0-9-]{0,31}$/.test(job);
  function get(job){
    assert(buffer&&valid(job));
    return tasks.get(job);
  }
  function stats(){return {...totals};}

  function add(job,item){
    const start=tick();
    const prev=get(job);
    const s=source(item);
    const first=parent.n+(prev?.tokens.length??0);
    assert(s.n>first&&s.n-parent.n<=maxTokens);
    for(let i=0;i<first;i++){
      assert.equal(s.tokens[i],i<parent.n?parent.tokens[i]:prev.tokens[i-parent.n]);
    }
    // Strip off everything the shared prefix or older pieces already contain.
    const rows=(s.n-first)*step;
    const data=Buffer.allocUnsafeSlow(rows+aux);
    totals.peakWriteScratch=Math.max(totals.peakWriteScratch,data.length);
    let p=0;
    function save(line,lo,hi){
      const end=p+hi-lo;
      for(const f of line){
        const a=Math.max(lo,f.start),b=Math.min(hi,f.stop);
        if(a>=b)continue;
        assert.equal(f.block.copy(data,p,f.pos+a-f.start,f.pos+b-f.start),b-a);
        p+=b-a;
      }
      assert.equal(p,end);
    }
    for(let i=0;i<upper;i++){
      for(const [a,b] of ranges(specs[i>>1],first,s.n))save(s.views[i],a,b);
    }
    assert.equal(p,rows);
    for(let i=upper;i<s.views.length;i++)save(s.views[i],0,s.spans[i].size);
    assert.equal(p,data.length);
    const offset=prev?.size??0;
    const tokens=s.tokens.slice(parent.n);
    const segments=[...(prev?.segments??[]),{offset,rows,n:s.n}];
    const signature=item.snap.signature;
    assert(digest(signature));
    const fd=prev?.fd??open(directory);
    try{
      transfer(writeSync,fd,data,0,p,offset);
      const t=tick();
      fdatasyncSync(fd);
      totals.flushMs+=tick()-t;
      assert.equal(fstatSync(fd).size,offset+p);
    }catch(e){if(!prev)closeSync(fd);throw e;}
    // Publish one descriptor after the entire append succeeds. The old extent stays valid.
    tasks.set(job,{fd,segments,size:offset+p,tokens,key:s.key,signature});
    totals.segments++;
    totals.written+=p;totals.writes++;
    totals.resident+=p;
    totals.peak=Math.max(totals.resident,totals.peak);
    totals.files=tasks.size;
    totals.peakFiles=Math.max(totals.peakFiles,totals.files);
    totals.idBytes+=tokens.byteLength-(prev?.tokens.byteLength??0);
    totals.peakIdBytes=Math.max(totals.peakIdBytes,totals.idBytes);
    totals.maxSegment=Math.max(p,totals.maxSegment);
    totals.writeMs+=tick()-start;
    return {n:s.n,bytes:p,rows,segments:segments.length,signature};
  }

  function load(job){
    const t=tick();
    const record=get(job);
    idle(); // a pending request could still own fragments of the working array
    if(!record)return null;
    const {fd,segments,tokens,signature,key}=record;
    const ids=Array.from(parent.tokens).concat(Array.from(tokens));
    const n=ids.length;
    const views=parent.views.slice();
    const spans=parent.spans.map((s,i)=>{
      if(i>=upper)return s;
      const spec=specs[i>>1];
      const size=Math.min(n,spec.capacityTokens)*spec.bytesPerToken;
      return {...s,size};
    });
    let begin=parent.n,p=0;
    for(const {offset,rows,n:end} of segments){
      assert(end>begin&&end<=n&&rows===(end-begin)*step);
      transfer(readSync,fd,buffer,p,rows,offset);
      const stop=p+rows;
      for(let i=0;i<upper;i++){
        for(const [a,b] of ranges(specs[i>>1],begin,end)){
          views[i]=cover(views[i],piece(buffer,p,a,b));
          p+=b-a;
        }
      }
      assert.equal(p,stop);
      begin=end;
    }
    assert.equal(begin,n);
    transfer(readSync,fd,buffer,p,aux,record.size-aux);
    for(let i=upper;i<spans.length;i++){
      const size=spans[i].size;
      views[i]=[piece(buffer,p,0,size)];
      p+=size;
    }
    assert.equal(p,step*tokens.length+aux);
    const size=spans.reduce((a,b)=>a+b.size,0);
    const s={n,size,spans,history:size-aux,tokens:Int32Array.from(ids),views,key};
    const start=tick();
    assert.equal(validate(s),signature,'Resident page mismatch');
    totals.verifyMs+=tick()-start;
    totals.readMs+=tick()-t;
    totals.read+=p;totals.reads++;
    return {snap:materialize(s,signature,p),ids,ticket:key};
  }

  function drop(job){
    const entry=get(job);
    assert(entry);
    idle();
    tasks.delete(job);
    closeSync(entry.fd);
    totals.resident-=entry.size;
    totals.segments-=entry.segments.length;
    totals.files=tasks.size;
    totals.idBytes-=entry.tokens.byteLength;
  }
  function close(){
    assert(buffer);
    for(const s of tasks.values())closeSync(s.fd);
    tasks.clear();
    // No future loads. The caller first destroys every image using the scratch buffer.
    totals.files=totals.segments=totals.idBytes=totals.resident=totals.scratch=0;
    buffer=null;
    return stats();
  }
  return Object.freeze({add,load,drop,close,stats,usage});
}
