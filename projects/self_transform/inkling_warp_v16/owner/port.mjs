import {createWriteStream} from 'node:fs';
import {once} from 'node:events';
import {serve} from './controller.mjs';

// One line per local request. Reject oversized or ambiguous messages as a whole.
export async function* messages(stream){
  const line=Buffer.alloc(65536);
  let used=0,discard=false;
  for await(const block of stream){
    for(const byte of block){
      if(byte===10){
        let value=null;
        if(!discard){
          try{
            const s=new TextDecoder('utf-8',{fatal:true}).decode(line.subarray(0,used));
            const request=JSON.parse(s);
            if(JSON.stringify(request)===s)value=request;
          }catch{}
        }
        used=0;discard=false;
        yield value;
        if(value?.op==='close'&&Object.keys(value).length===1)return;
      }else if(!discard){
        if(used===line.length)discard=true;
        else line[used++]=byte;
      }
    }
  }
  if(used||discard)yield null;
}

export async function run(runtime){
  const out=createWriteStream(null,{fd:3});
  async function send(v){
    if(!out.write(JSON.stringify(v)+'\n'))await once(out,'drain');
  }
  try{await serve(runtime,messages(process.stdin),send);}
  finally{
    out.end();
    await once(out,'finish');
  }
}
