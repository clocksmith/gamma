// Local Reploid Grep comparison. No network or real data in the test filesystem.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { performance } from 'node:perf_hooks';
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

export const revisions = [
  ['92899edeff9c893759f757eaf47e382e368e4d0c','c04ab6e6fdb76c5ecd8b533556292ed986431007caacb0157393a9ead9a26c54'],
  ['706df0374ba4e56c0285220a191fd34b31edbbc4','6cc9c17b15b8b4d273c53e01040ac42d140928bf10b7c4218dacb27350b4ffca'],
];
export const hash = data => createHash('sha256').update(data).digest('hex');
export const roots=['/notes','/drafts','/docs'];
export const dictionary=['plum','lake','cedar','elm','sun','dusk'];

export async function originals(repo){
  const out=[];
  for(const [id,sha] of revisions){
    const code=execFileSync('git',['-C',repo,'cat-file','blob',id+':self/tools/Grep.js']);
    assert.equal(hash(code),sha);
    const mod=await import('data:text/javascript;base64,'+code.toString('base64'));
    assert.equal(mod.tool.name,'Grep');
    assert.equal(mod.tool.readOnly,true);
    out.push(mod.default);
  }
  return out;
}

export function parse(text){
  const q=text.toLowerCase().replace(/[’]/g,"'").replace(/[-–—]/g,' ');
  const path=roots.filter(root=>new RegExp(root+'(?:/|\\b)').test(q));
  const words=dictionary.filter(word=>new RegExp('\\b'+word+'\\b').test(q));
  if(path.length!==1||words.length!==1)return null;
  const local=/non ?recursive|not recursive|no recursion|without (?:any )?recurs|(?:exclude|skip|avoid|except|ignore|exclud\w+|outside of|omit|but not|not in|without|no|never|don't|do not|do n’t|stay out|leave out|stop before|nothing|not)\b.{0,37}\b(?:sub|child|descend|inside|below|beneath|underneath|nest|recurs|deeper|drill|down|enter|dive|follow|going into)|(?:^|\b)(?:top|first) level|immediate|directly (?:inside|in|under)|itself|shall?ow|flat (?:file|search)|current (?:folder|directory) only/.test(q);
  const deep=/recurs|sub ?(?:dir|folder)|descend|child|nest|tree|deep|everywhere|all levels|below|beneath|whole|down|all the way/.test(q);
  const insensitive=/case insensitive|ignore\w* (?:the |letter )?case|case (?:does(?: not|n't)|won't|should(?: not|n't)|irrelevant|doesnt|agnostic|independent|blind|off)|(?:without|don't|do not|doesn't|not|no|disregard|ignoring|regardless|irrespective|forget|any|either|every|all|mixed|across|fold)\b.{0,22}(?:case|capitali[zs]|upper)|upper.{0,12}lower|lower.{0,12}upper|(?:ignore|disregard)\w* capital|any (?:letter )?casing|casefold|casing (?:doesn|irrelevant)/.test(q);
  return {pattern:words[0],path:path[0],recursive:!local && (deep||!/only|just/.test(q)),ignoreCase:insensitive};
}

export function adapt(intent,version){
  if(!intent)return 'clarify';
  if(!version&&!intent.recursive)return 'unsupported';
  return {...intent};
}

// The oracle is separate from the text parser and from the tools' own regexps.
export function expected(row,version){
  const [,path,pattern,recursive,ignoreCase]=row;
  if(pattern===null)return 'clarify';
  if(recursive===false&&version===0)return 'unsupported';
  return {pattern,path,recursive,ignoreCase};
}

export async function replay(call,spec){
  if(typeof spec==='string'){
    assert(['clarify','unsupported'].includes(spec));
    return {code:spec,access:[],lines:[]};
  }
  const {pattern,path,recursive,ignoreCase}=spec;
  assert(dictionary.includes(pattern)&&roots.includes(path));
  assert.equal(typeof recursive,'boolean');
  assert.equal(typeof ignoreCase,'boolean');
  const files=[path+'/a',path+'/child/b',path+'/child/leaf/c'];
  const access=[];
  const rows=dictionary.flatMap(t=>[t,t.toUpperCase()]);
  const VFS={list:async p=>{assert.equal(p,path);return files;},
    read:async p=>{assert(files.includes(p));access.push(p);return rows.join('\n');}};
  const result=await call(spec,{VFS});
  return {code:'call',access,lines:result.split('\n')};
}

function truth(spec){
  if(typeof spec==='string')return {code:spec,access:[],lines:[]};
  const {pattern,path,ignoreCase,recursive}=spec;
  const access=(recursive?['/a','/child/b','/child/leaf/c']:['/a']).map(k=>path+k);
  const pos=dictionary.indexOf(pattern)*2+1;
  const lines=access.flatMap(p=>[p+':'+pos+':'+pattern,
      ...(ignoreCase?[p+':'+(pos+1)+':'+pattern.toUpperCase()]:[])]);
  return {code:'call',access,lines};
}

export function validate(row){
  assert(Array.isArray(row)&&row.length===5);
  const [question,path,pattern,recursive,ignoreCase]=row;
  assert(typeof question==='string'&&question.length>0&&question.length<500&&roots.includes(path));
  assert((pattern===null||dictionary.includes(pattern))&&typeof recursive==='boolean'&&typeof ignoreCase==='boolean');
}

export async function exercise(tools,rows){
  const events=[];
  for(const row of rows){
    validate(row);
    const [text,path,term,recurse,ignoreCase]=row;
    const probe={pattern:term,path,recursive:recurse,ignoreCase};
    const versions=[0,1,0], tests=[];
    let previous,first;
    for(const version of versions){
      const start=performance.now();
      const spec=adapt(parse(text),version);
      const result=await replay(tools[version],spec);
      const value=JSON.stringify([spec,result]);
      const elapsed=performance.now()-start;
      const target=expected(row,version);
      const fixed=adapt(term===null?null:probe,version);
      assert.deepEqual(fixed,target);
      assert.deepEqual(await replay(tools[version],fixed),truth(target));
      const valid=JSON.stringify([target,truth(target)])===value;
      const digest=hash(value);
      if(previous===1)assert.equal(digest,first);
      if(previous===undefined)first=digest;
      previous=version;
      tests.push({version,valid,digest,ms:elapsed});
    }
    const type=term===null?'missing':recurse?'same':'changed';
    if(type==='changed'){
      const raw=await replay(tools[0],probe);
      assert.equal(raw.access.length,3);
      assert.equal((await replay(tools[1],probe)).access.length,1);
    }
    events.push({case:hash(text),type,tests});
  }
  return events;
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  const [repo,file]=process.argv.slice(2);
  const rows=JSON.parse(readFileSync(file));
  const events=await exercise(await originals(repo),rows);
  assert.equal(new Set(events.map(q=>q.case)).size,rows.length);
  console.log(JSON.stringify({sources:revisions,node:process.version,input:hash(JSON.stringify(rows)),events}));
}
