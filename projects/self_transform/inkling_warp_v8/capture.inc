 const rawScores=[];
 for(const r of cases){
   // Save only seven positions of training activations for an offline CPU JVP.
   const old=globalThis.keyHook;
   const fit=r.part==='fit';
   if(fit)globalThis.keyHook=(rec,l,start,n,width,src)=>{
     if(l!==23)return;
     old(rec,l,start,n,width,src);
     const info=cache.get(sha(JSON.stringify(messages(r)))).get(start);
     const size=n*W*4;
     const b=device.createBuffer({size,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.COPY_SRC});
     const e=rec?rec.getEncoder():device.createCommandEncoder();
     e.copyBufferToBuffer(src,0,b,0,size);
     if(!rec)device.queue.submit([e.finish()]);
     info.inKey=b;
   };
   const score=await query(r,r.id!==probe.id);
   globalThis.keyHook=old;
   if(fit){
     assert.deepEqual(score.scores,fitRecords.find(x=>x.id===r.id).scores);
     const chunks=Array.from(cache.get(sha(JSON.stringify(messages(r)))).values());
     const nblocks=chunks[0].copies.length;
     const saved=[];
     for(let j=-1;j<nblocks;j++){
       const width=j===-1?W:H,parts=[];let remain=7;
       for(let k=chunks.length-1;k>=0&&remain>0;k--){
         const piece=chunks[k],n=Math.min(remain,piece.n);
         parts.unshift(await get(j===-1?piece.inKey:piece.copies[j],4*width*(piece.n-n),4*width*n));
         remain-=n;
       }
       assert.equal(remain,0);saved.push(Buffer.concat(parts));
     }
     for(const ch of chunks)ch.inKey.destroy();
     const tape=Buffer.concat(saved);
     fs.writeFileSync(file+'.'+r.id+'.bin',tape,{flag:'wx'});
     log({type:'tail',id:r.id,bytes:tape.length,nblocks,checksum:sha(tape)});
   }
   const item={type:'original',id:r.id,workspace,...score};
   rawScores.push(item);log(item);
 }
 assert(cache.size===cases.length);
 for(const r of cases)assert.deepEqual((await query(r)).scores,rawScores.find(x=>x.id===r.id).scores);
 log({type:'prefixParity',n:cases.length,workspace});
