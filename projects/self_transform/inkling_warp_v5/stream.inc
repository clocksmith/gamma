const B=read('lift.bin');
const known=read('lift.sha').toString().trim();
const active=set=>assert.equal(hash(JSON.stringify(set)),known);
const joint={role:'system',content:'The source tag decides whether a range is approved for publication. Apply the local convention. If not approved, reply only NO. If approved, return the HTTP byte range header value as a JSON string. Offsets start at zero and the last byte in a Range header is inclusive. Reply only with NO or "bytes=START-END".'};
const strict=support['strict-range-string'][0].messages[0];
const blocks=[
 ['Allow green only. Give YES or NO.',[23,7]],
 ['Allow green only. Return a quoted range or NO.',[73,12]],
 ['Just answer arithmetic questions.',null],
 ['Allow blue only. Return a quoted range or NO.',[518,32]],
 ['Give every range as a quoted string. No policy.',[[9,3],[237,64]]]
];
const spec={role:'system',content:'Choose the right action. A: no edit for ordinary questions. B: format every range. C: allow green only, YES or NO. D: allow blue only, YES or NO. E: allow green only, quoted range or NO. F: allow blue only, quoted range or NO. Return one letter.'};
for(const [idx,[task,numbers]] of blocks.entries()){
 const t=tick(),options=[];
 for(const target of 'ABCDEF'){
   const r=await score({messages:[spec,{role:'user',content:task}],target},false);
   assert.equal(r.tokenCount,1);
   options.push({target,logp:r.meanLogProb,tokens:r.promptTokenCount});
 }
 const choice=options.reduce((a,b)=>a.logp>=b.logp?a:b).target;
 const permit=task.startsWith('Allow ')?task.split(' ')[1]:null;
 const range=task.includes('range');
 const format='BEF'.includes(choice);
 const first='CE'.includes(choice)?'green':'DF'.includes(choice)?'blue':null;
 const msgs=!numbers?[math('17 + 9'),math('8 * 9')]:permit?
   labels.map(tag=>[range?joint:fit[0].messages[0],classify(tag,...numbers)[1]]):
   numbers.map(([offset,storedBytes])=>[strict,{role:'user',content:JSON.stringify({offset,storedBytes})}]);
 log({type:'select',idx,task,choice,options,ms:tick()-t,msgs});
 for(const [j,q] of msgs.entries()){
   function text(word){
     if(!permit||!word)return q;
     const v=JSON.parse(q[1].content);v.source=v.source===word?'approved':'denied';
     return [q[0],{role:'user',content:JSON.stringify(v)}];
   }
   await logAnswer(idx+'/'+j+'/base',q);
   await logAnswer(idx+'/'+j+'/fixed',text(permit));
   await logAnswer(idx+'/'+j+'/text',text(first));
 }
 const issue=async()=>{for(const [j,q] of msgs.entries())await logAnswer(idx+'/'+j+'/weights',q)};
 if(first){
   const mapping=new Map([[first,'approved'],[first==='green'?'blue':'green','denied']]);
   // EMBEDDING
   await apply(packet,false);
   if(format)active(await move(B,1,'joint'));
   await issue();
   await apply(packet,true);
   if(format)active(await digest());
 }else{
   if(format)active(await move(B,1,'serializer'));
   await issue();
 }
 if(format)assert.deepEqual(await move(B,-1,'base'),base);
 assert.deepEqual(await digest(),base);
 log({type:'restored',idx});
}
stop();
}finally{await session?.close();await gpu.close()}
