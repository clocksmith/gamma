// Exercise the actual line protocol through the same two process boundaries as the GPU run.
// Substitute only the process guard and tensor calls. No device, network or service access.
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {createInterface} from 'node:readline';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {join,resolve} from 'node:path';

const [folder,names,mode]=process.argv.slice(2);
const files=resolve(folder);
if(mode==='pass'){
  const file=fileURLToPath(new URL('./test.mjs',import.meta.url));
  const session=spawn(process.execPath,[file,folder,names,'port'],{stdio:[0,'ignore','inherit',3]});
  const [rc,signal]=await once(session,'exit');
  assert.equal(signal,null);assert.equal(rc,0);
}else{
  const {trial}=await import(pathToFileURL(join(files,'trial.mjs')));
  async function exercise(previous){
    const pipe=spawn(process.execPath,[process.argv[1],folder,names,'pass'],
                     {stdio:['pipe','ignore','inherit','pipe']});
    const end=once(pipe,'exit');
    const it=createInterface({input:pipe.stdio[3],crlfDelay:Infinity})[Symbol.asyncIterator]();
    async function read(){
      const {value,done}=await it.next();
      assert(!done);
      return JSON.parse(value);
    }
    try{
      assert((await read()).ready);
      let n=0;
      const result=await trial(async r=>{
        pipe.stdin.write(JSON.stringify(r)+'\n');
        const reply=await read();
        assert.equal(reply.n,++n);
        return reply;
      },previous);
      console.log(n,'acknowledged messages');
      return result;
    }finally{
      pipe.stdin.end();
      assert.deepEqual(await end,[0,null]);
    }
  }
  const a=await exercise(null);
  const b=await exercise(a);
  assert.deepEqual(a.reference,b.reference);
}
