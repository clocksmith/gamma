from pathlib import Path
s=Path('dispatch.mjs').read_text().split('const jointSystem=')[0]
s=s.replace("read('dispatch.mjs')","read('choose.mjs')").replace("session.supportsGenerationContext===true","session.supports('generationContext')")
s=s.replace("'silver','gold',","")
s=s[:s.index("const contracts=")]+"""const contracts=[
  'Today only '+labels[0]+' may publish. Withhold '+labels[1]+'.',
  'Perform school arithmetic with no publication policy.',
  'Withhold '+labels[0]+'. Publication is permitted only for '+labels[1]+'.',
  'Answer a multiplication or addition question. No approval rules apply.'
];
"""+s[s.index('for(let i=0;i<4;i++){\n  const text='):]
s=s[:s.index('  const spec=')]+"""  const spec=[{role:'system',content:'Choose one action for the written task. A = allow '+labels[0]+', reject '+labels[1]+'. B = allow '+labels[1]+', reject '+labels[0]+'. C = no publication policy applies. Respond with only A, B or C.'},{role:'user',content:text}];
  const options=[labels.join(' '),[...labels].reverse().join(' '),'KEEP'];
  const candidates=[];
  const begin=tick();
  for(const target of 'ABC'){
    const t=tick(),r=await score({messages:spec,target},false);
    assert.equal(r.tokenCount,1);
    candidates.push({target,logp:r.meanLogProb,ms:tick()-t,tokens:r.promptTokenCount});
  }
  const command=options[candidates.reduce((idx,c,j)=>c.logp>candidates[idx].logp?j:idx,0)];
  log({type:'reply',name:i+'/compile',text:command,policy:text,candidates,ms:tick()-begin});
"""+s[s.index('  const order=command'):]
s=s.replace("['Only ','The approved source is ']","['Today only ','Publication is permitted only for ']").replace("76 + 24","21 + 58").replace("14 * 9","15 * 7").replace("38 + 27","35 + 29").replace("11 * 8","13 * 8")
s=s.replace('[[80+7*i,20],[600+13*i,8]]','[[54+21*i,40],[360+33*i,16]]')
s+="stop();\n}finally{await session?.close();await gpu.close()}\n"
Path('choose.mjs').write_text(s)
Path('choose.sh').write_text(Path('dispatch.sh').read_text().replace('dispatch','choose'))
