 if(mode!=='smoke'){
   assert.equal(setup.ht,'f32');
   const ex=JSON.parse(read('examples.json')),support=JSON.parse(read('support.json'));
   const plans=mode==='check'?JSON.parse(read('plans.json')):null;
   const instruction={
     refund:'Is the customer asking for money back now, not just mentioning a refund or asking for a different remedy?',
     delivery:'Is the customer asking now for delivery status, location or arrival time?'
   };
   function prompt(r,few){
     const demo=few?ex.filter(a=>a.block===r.block&&a.pair<3)
       .map(a=>a.text+' => '+support[a.id]+'\n').join(''):'';
     return [{role:'system',content:instruction[r.policy]+' Answer YES or NO.'},
       {role:'user',content:demo+r.text+' =>'}];
   }
   log({type:'data',mode,examples:hash(read('examples.json')),support:hash(read('support.json')),
        plans:plans?hash(read('plans.json')):null});
   if(mode==='base'){
     const [a,b]=await rows();
     const diff=Float32Array.from(unpack(a,'f16'),(v,i)=>v-half(b.readUInt16LE(i*2)));
     a.fill(0);b.fill(0);
     log({type:'feature',difference:Buffer.from(diff.buffer).toString('base64')});diff.fill(0);
   }
   let i=0;
   for(const r of ex){
     if(mode!=='base'&&r.pair<3)continue;
     if(mode!=='check'){
       if(i++ < Number(process.env.SKIP||0))continue;
       const result=await infer(prompt(r,mode==='prompt'));
       log({type:mode,id:r.id,...result,...(mode==='base'?{vector:hidden.toString('base64')}:{})});
     }else{
       if(r!==ex.find(a=>a.block===r.block&&a.pair===3))continue;
       for(const arm of (r.block%2?['fixed','evolving']:['evolving','fixed'])){
         if(i++ < Number(process.env.SKIP||0))continue;
         const packet=Buffer.from(plans[r.block][arm],'base64');
         const install=await swap(packet);
         const results=[];
         for(const a of ex.filter(a=>a.block===r.block&&a.pair>2)){
           results.push({id:a.id,...await infer(prompt(a,false))});
         }
         const revert=await swap(packet);
         assert.deepEqual(revert.sha,root);
         log({type:'check',block:r.block,arm,install,results,revert});
       }
     }
   }
   assert.deepEqual(await stamps(),root);
   const replay=await infer(sample);assert.deepEqual(replay.scores,warm.scores);log({type:'replay',replay});
 }
