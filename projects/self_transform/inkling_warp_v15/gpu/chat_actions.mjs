// Local implementations of the two pinned Grep tools. All reads go to an in-memory fixture.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {parse,adapt,revisions,replay,hash} from './scope.mjs';
import {interpret} from './interpret.mjs';

export const source='b478d0b70d9edc07e6612dbc0d34f4fc93acc6d35546a485eec14c20278d443f';

export async function engine(dir){
  const buf=readFileSync(resolve(dir,'conversation.json'));
  assert.equal(hash(buf),source);
  const pack=JSON.parse(buf);
  const tools=[];
  for(const [i,[,digest]] of revisions.entries()){
    const s=readFileSync(resolve(dir,'grep'+i+'.txt'));
    assert.equal(hash(s),digest);
    const mod=await import('data:text/javascript;base64,'+s.toString('base64'));
    assert.equal(mod.tool.name,'Grep');
    assert.equal(mod.tool.readOnly,true);
    tools.push(mod.default);
  }
  // A malformed or missing literal is never supplied to the simulated tool.
  // Classify a blocked call separately. The judge must still count it as wrong.
  async function execute(version,index,choice){
    const text=pack.questions[index].text;
    assert(version===0||version===1);
    const s=performance.now();
    let spec;
    if(choice===null){
      spec=adapt(interpret(text),version);
      choice=spec==='clarify'?4:spec==='unsupported'?5:2*Number(spec.recursive)+Number(spec.ignoreCase);
    }else if(choice>3){
      spec=choice===4?'clarify':'unsupported';
    }else{
      const literal=parse(text);
      if(!literal)return {choice,blocked:true,access:0,digest:hash('blocked'),action:performance.now()-s};
      const {pattern,path}=literal;
      spec={pattern,path,recursive:choice>=2,ignoreCase:Boolean(choice%2)};
    }
    assert((version?pack.new:pack.old).includes(choice));
    const result=await replay(tools[version],spec);
    const digest=hash(JSON.stringify([spec,result]));
    return {choice,blocked:false,access:result.access.length,digest,action:performance.now()-s};
  }
  return {pack,execute};
}
