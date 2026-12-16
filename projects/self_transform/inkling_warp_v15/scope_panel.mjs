// Recount the original control and exercise the revised parser under both verified Grep revisions.
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {performance} from 'node:perf_hooks';
import {hash,exercise,originals,adapt,expected,parse,replay,revisions} from './scope.mjs';
import {interpret,validateIntent} from './interpret.mjs';

export const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
export const sig=obj=>hash(JSON.stringify(obj));

async function trial(tools,row,read){
  const records=[];
  for(const v of [0,1,0]){
    const start=performance.now();
    const intent=read(row[0]);
    assert(validateIntent(intent));
    const spec=adapt(intent,v);
    const actual=await replay(tools[v],spec);
    const output=sig([spec,actual]);
    const end=performance.now();
    const goal=expected(row,v);
    const reference=await replay(tools[v],goal);
    const ok=same(goal,spec)&&same(actual,reference);
    const wrongRead=actual.access.some(k=>!reference.access.includes(k));
    const wrongStop=typeof spec==='string'&&typeof goal!=='string';
    records.push({v,ok,wrongRead,wrongStop,output,ms:end-start});
  }
  assert.equal(records[0].output,records[2].output);
  return records;
}

async function panel(repo,path){
  const tools=await originals(repo);
  const rows=JSON.parse(readFileSync(path,'utf8'));
  const pre=await exercise(tools,rows);
  const events=[];
  for(const [i,row] of rows.entries()){
    const [text,directory,term,recursive,ignoreCase]=row;
    const typed=()=>term===null?null:{pattern:term,path:directory,recursive,ignoreCase};
    const result={id:hash(text),group:pre[i].type};
    for(const [mode,read] of Object.entries({typed,first:parse,revised:interpret})){
      result[mode]=await trial(tools,row,read);
      if(mode==='first')assert(result.first.every((x,j)=>x.output===pre[i].tests[j].digest));
      if(mode==='typed')assert(result.typed.every(q=>q.ok));
    }
    events.push(result);
  }
  assert.equal(new Set(events.map(e=>e.id)).size,rows.length);
  return {versions:revisions,node:process.version,input:sig(rows),events};
}

if(process.argv[1]?.endsWith('/scope_panel.mjs'))console.log(JSON.stringify(await panel(...process.argv.slice(2))));
