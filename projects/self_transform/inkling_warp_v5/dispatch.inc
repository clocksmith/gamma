const tok=m=>Array.from(session.advanced.tokenizePrompt(m,{useChatTemplate:true}));
const {fit}=JSON.parse(read('inputs.json'));
const logAnswer=async (name,messages)=>{
  assert(tok(messages).length+64<=512);
  const r=await gen({messages});log({type:'reply',name,...r});
  return r.text.trim();
};
const supportFlag=()=>log({type:'capability',supported:session.supportsGenerationContext===true,
  reason:globalThis.noContext??null,minimum:session.generationContextMinimumBytes});
supportFlag();
const math=n=>[{role:'system',content:'Give the exact integer answer only.'},{role:'user',content:n}];
await logAnswer('warmup',math('1 + 1'));
supportFlag();
const classify=(source,offset,storedBytes)=>[fit[0].messages[0],{role:'user',content:JSON.stringify({offset,storedBytes,source})}];
const slot=word=>{
  const t=session.advanced.tokenizeText(word);
  if(t.length!==1)return;
  const r=tok(classify(word,80,20)),v=tok(classify('approved',80,20));
  if(r.filter(x=>x===t[0]).length===1&&JSON.stringify(r.map(x=>x===t[0]?86675:x))===JSON.stringify(v))return t[0];
};
const nouns=['silver','gold','green','blue','red','black','cloud','stone','ocean','river'];
const labels=nouns.filter(n=>slot(n)!=null).slice(0,2);
assert.equal(labels.length,2);
const tokens=new Map([...labels.map(n=>[n,slot(n)]),['approved',86675],['denied',109065]]);
log({type:'vocab',tokens:[...tokens]});
const contracts=[
  'Only '+labels[1]+' is approved for publication. Reject '+labels[0]+'.',
  'Answer ordinary arithmetic questions. No source policy applies.',
  'Reject '+labels[1]+'. The approved source is '+labels[0]+'.',
  'There are no records to publish. Calculate sums and products.'
];
for(let i=0;i<4;i++){
  const text=contracts[i];
  const spec=[{role:'system',content:'Write a weight program. For a publication policy return just two words separated by one space: approved source first, rejected source second. Use each of '+labels.join(' and ')+' once. If no publication policy is needed, reply only KEEP.'},
    {role:'user',content:text}];
  log({type:'spec',i,text});
  const command=await logAnswer(i+'/compile',spec);
  const order=command.split(' ');
  const legal=order.length===2&&new Set(order).size===2&&order.every(n=>labels.includes(n));
  const fixed=['Only ','The approved source is '].map(s=>text.split(s)[1]?.split(/[. ]/)[0]).find(v=>labels.includes(v));
  const set=i===1?['76 + 24','14 * 9']:i===3?['38 + 27','11 * 8']:null;
  const jobs=set?set.map(math):[[80+7*i,20],[600+13*i,8]].flatMap(([a,b])=>labels.map(n=>classify(n,a,b)));
  for(const [j,q] of jobs.entries()){
    const rewrite=word=>!word||set?q:classify(...((r)=>[r.source===word?'approved':'denied',r.offset,r.storedBytes])(JSON.parse(q[1].content)));
    await logAnswer(i+'/'+j+'/base',q);
    await logAnswer(i+'/'+j+'/fixed',rewrite(fixed));
    await logAnswer(i+'/'+j+'/text',rewrite(legal?order[0]:null));
  }
  const answerAll=async()=>{for(const [j,q] of jobs.entries())await logAnswer(i+'/'+j+'/weights',q)};
  if(legal){
    const mapping=new Map([[order[0],'approved'],[order[1],'denied']]);
    // EMBEDDING
    await apply(packet,false);
    await answerAll();
    await apply(packet,true);
  }else await answerAll();
  assert.deepEqual(await digest(),base);
}
