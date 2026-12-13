 if(mode==='prompt'){
   const {retrieve}=await import('./alternatives.mjs');
   globalThis.keyHook=null;globalThis.logitHook=null;globalThis.readProjection=null;
   session.require('generationContext');
   let ctx=null,prior=null;
   try{
     for(const r of cases.slice(8,24)){
       const start=performance.now();
       const text=retrieve(r,cases.slice(0,8));
       const demos=text.slice(0,-r.text.length);
       assert(text.endsWith(r.text)&&demos.length>0);
       const tok=x=>Array.from(session.advanced.tokenizePrompt(messages({...r,text:demos+x}),{useChatTemplate:true}));
       const x=tok('A'),y=tok('Z'),end=x.findIndex((t,i)=>t!==y[i]);
       const ids=tok(r.text);
       assert(end>0&&ids.length<512);
       assert.deepEqual(ids.slice(0,end),x.slice(0,end));
       if(prior!==demos){
         ctx?.close();
         ctx=session.createGenerationContext({maxBytes:512*1024**2});
         prior=demos;
       }
       const prepMs=performance.now()-start;
       for(const arm of r.id%2?['cached','cold']:['cold','cached']){
         const cache=arm==='cached';
         if(cache)globalThis.fixedDemoPrefix=x.slice(0,end);
         else delete globalThis.fixedDemoPrefix;
         guard();await session.resetGenerationState();
         const t=performance.now();
         const result=await session.generate(messages({...r,text}),{useChatTemplate:true,maxTokens:1,
            temperature:0,topP:1,topK:1,repetitionPenalty:1,signal,...(cache?{generationContext:ctx}:{})});
         await access.settle();guard();assert.equal(access.outOfMemory().count,0);
         assert.equal(typeof result.outputText,'string');
         log({type:'generated',arm,id:r.id,text:result.outputText,ms:performance.now()-t,
           tokens:ids.length,prefix:end,group:hash(demos),prepMs,cache:cache?ctx.getStats():null});
       }
     }
   }finally{ctx?.close();delete globalThis.fixedDemoPrefix}
   const after=await digest();assert.equal(after,before);log({type:'restored',after});
 }
