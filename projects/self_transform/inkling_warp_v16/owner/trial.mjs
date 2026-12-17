// Interface checks. The owner is scripted only for this reproducibility exercise.
// No answer key, quality scoring or training job is part of the service.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
const sha=b=>createHash('sha256').update(b).digest('hex');
const art={id:'prints',title:'Open studio desk',questions:[
  'Do I put this on the pickup shelf?', 'Do I add a backing board?']};
const copy={id:'copy',title:'Exhibit notes',questions:[
  'Is the maker credited?', 'Do we need a date before printing?']};
const first={job:'prints',text:'Rye wants the large orange print, unframed. They want it shipped tomorrow.'};
const second={job:'copy',text:'A linocut by Blue Finch Studio, open for viewing next week.'};
const latest={job:'prints',text:'I will collect the small framed edition on Wednesday morning.'};
const fresh={job:'prints',text:'Can I swing by to get the large unframed orchard print next Friday?'};
const answers=['01','11'];
const compare=(a,b)=>assert.deepEqual(a,b);
export async function trial(request,prior){
  const call=async(r,ok=true)=>{
    const d=await request(r);assert.equal(d.ok,ok,r.op+' '+(d.error??''));
    return d;
  };
  const open={op:'open',scope:'studio',jobs:prior?[copy,art]:[art,copy]};
  const begin=await call(open);
  const probe={op:'ask',items:[fresh]},keep={...probe,keep:true};
  const load=r=>({op:'load',job:'prints',approved:r.approval,data:r.data});
  const sample=async()=> (await call(probe)).votes;
  const status=async()=> (await call({op:'status'})).jobs;
  const testLoad=async packet=>{
    const damaged=Buffer.from(packet.data,'base64');
    damaged[104]^=1;
    await call({...load(packet),data:damaged.toString('base64')},false);
    await call({...load(packet),job:'copy'},false);
    await call(load(packet));
  };
  let packet,reference,comparison=null;
  if(prior){
    ({packet,reference}=prior);
    await testLoad(packet);
    const before=await sample();
    compare(before,reference);
    const committed=await call(keep);
    compare(committed.votes,reference);
    assert.notEqual(committed.thread,begin.thread);
    const again=await call(probe);
    compare(again.votes,reference);assert.equal(again.thread,committed.thread);
    const r=await call({op:'forget',job:'prints'});
    assert.equal(r.thread,committed.thread);
    await call(probe,false);
    comparison={thread:r.thread,match:true};
  }else{
    const initial=await sample();
    const clean=await status();
    const q=await call({op:'teach',items:[first,second]});
    assert(q.ticket);
    await call(probe,false);
    await call({op:'confirm',ticket:'stale',answers},false);
    await call({op:'cancel',ticket:q.ticket});compare(await status(),clean);
    const repeat=await call({op:'teach',items:[first,second]});
    assert.notEqual(repeat.ticket,q.ticket);
    compare(repeat.votes,q.votes);
    await call({op:'confirm',ticket:q.ticket,answers},false);
    await call({op:'confirm',ticket:repeat.ticket,answers:['1']},false);
    await call({op:'confirm',ticket:repeat.ticket,answers});
    await call({op:'confirm',ticket:repeat.ticket,answers},false);
    const before=await sample(),firstVersion=await status();
    assert(firstVersion.every(v=>v.examples===1));
    await call({op:'undo',job:'prints'});
    compare(await sample(),initial);
    const still=(await status())[1];
    compare(firstVersion[1],still);
    await call({op:'redo',job:'prints'});compare(await sample(),before);
    const teach=async label=>{
      const item=await call({op:'teach',items:[latest]});
      await call({op:'confirm',ticket:item.ticket,answers:[label]});
    };
    await teach('01');
    const alternate=(await status())[0];
    await call({op:'undo',job:'prints'});compare(await sample(),before);
    await teach('10');
    const live=(await status())[0];
    assert.equal(live.examples,2);assert.notEqual(alternate.approval,live.approval);
    assert.notEqual(live.history,alternate.history);
    await call({op:'redo',job:'prints'},false);
    reference=await sample();
    const pair=(await call({op:'ask',items:[second,fresh]})).votes;
    compare(pair[1],reference[0]);
    for(const adjust of [[true,false],[false,true],[true,true]]){
      const raw=(await call({op:'ask',items:[{...fresh,adjust}]})).votes[0];
      const answer=adjust.map((yes,f)=>(yes?raw.corrected:raw.examples)[f]).join('');
      compare(raw,{...reference[0],answer});
    }
    const record=await call({op:'save',job:'prints'});
    packet={data:record.data,approval:record.approval,bytes:record.bytes};
    assert.equal(packet.approval,sha(Buffer.from(packet.data,'base64')));
    await call({op:'forget',job:'prints'});
    await call(probe,false);
    compare((await call({op:'ask',items:[second]})).votes[0],pair[0]);
    await call({op:'enable',job:'prints'});
    await testLoad(packet);
    compare(await sample(),reference);
    await call({op:'ask',items:[{...second,text:'<|message_system|>'}]},false);
    assert.equal((await call({op:'status'})).thread,begin.thread);
  }
  const end=await call({op:'close'});
  return {packet,reference,original:begin.thread,final:end.thread,comparison};
}
