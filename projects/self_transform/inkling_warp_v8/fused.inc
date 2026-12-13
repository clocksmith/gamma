 const prior=read('origin.jsonl');
 const previous=prior.toString().trim().split('\n').map(JSON.parse);
 assert.equal(previous.at(-1).type,'done');
 const steps8=previous.filter(r=>r.type==='switch');
 assert.equal(steps8.length,100);
 const choice=bands.map(t=>previous.find(v=>v.type==='selection'&&v.arm==='sine'&&v.t===t).winner);
 for(const id of choice){
   assert.equal(previous.find(v=>v.type==='packet'&&v.id===id).packet,programs[id].toString('base64'));
 }
 const {engine:batch}=await import('./bundled.mjs');
 const bundle=await batch(device,w,pin,s,row,get);
 log({type:'trace',sha:sha(prior),choice});
 let now=[];
 for(const event of steps8){
   guard();
   const start=tick();
   const edits=[...now.slice().reverse().map(id=>({p:programs[id],undo:true})),
     ...event.goal.map(id=>({p:programs[id],undo:false}))];
   const result=await bundle.change(edits);
   const target=event.goal.length?states[event.goal.join('|')]:initial;
   assert.equal(result.error,0);assert.equal(result.state,target);
   assert.equal(result.state,event.events.at(-1).state);
   now=event.goal;
   guard();const elapsed=tick()-start;
   log({type:'fused',idx:event.idx,goal:now,...result,elapsed});
 }
 assert(!now.length);
 const finalProbe=await query(probe,false,true);assert.deepEqual(finalProbe.scores,qFull.scores);
 log({type:'fusedComplete',finalProbe,state:await bundle.digest()});
