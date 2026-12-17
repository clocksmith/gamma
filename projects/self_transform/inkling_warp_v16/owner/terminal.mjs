// A small interactive front end. Files are read or written only on an explicit local command.
import {createInterface} from 'node:readline';
import {readFileSync,writeFileSync,statSync} from 'node:fs';
const show=bits=>[...bits].map(v=>v==='1'?'Yes':'No').join(' / ');
const count=n=>n+(n===1?' example':' examples');
const help='ask · teach · save · load · undo · redo · forget · enable · status · exit';

export async function terminal(request){
  const rl=createInterface({input:process.stdin,terminal:process.stdin.isTTY===true,
                            output:process.stdout,crlfDelay:Infinity,historySize:0});
  const lines=rl[Symbol.asyncIterator]();
  const eof=Symbol();
  const read=async label=>{
    process.stdout.write(label+'  ');
    const r=await lines.next();if(r.done)throw eof;return r.value.trim();
  };
  async function pair(j){
    const answers=[];
    for(const q of j.questions){
      while(true){
        const a=(await read(q+'  [yes/no/skip]')).toLowerCase();
        if(a==='skip'||!a)return null;
        if(['y','yes','n','no'].includes(a)){answers.push(a.charAt(0)==='y'?'1':'0');break;}
      }
    }
    return answers.join('');
  }
  try{
    console.log('Inkling 2 Mini · Private lesson session\nOne local operator. Use fictional material. Only job items go into a lesson. The study conversation is separate.');
    console.log('Use a short lowercase name for this library. Reuse the same name and questions to reopen a saved file.');
    const scope=await read('Library name');
    const jobs=[];
    while(jobs.length<20){
      const id=await read('Job ID in lowercase'+(jobs.length?' or Enter to begin':''));
      if(!id&&jobs.length)break;
      const title=await read('Job title');
      const questions=[await read('First yes or no question'),await read('Second yes or no question')];
      jobs.push({id,title,questions});
    }
    const opened=await request({op:'open',scope,jobs});
    if(!opened.ok){console.log(opened.error);return;}
    console.log('Ready. Use teach to offer an example, then supply your own decisions.');
    const select=async()=>{
      const key=await read('Job ('+jobs.map(j=>j.id).join(', ')+')');
      return jobs.find(j=>j.id===key);
    };
    while(true){
      const op=(await read('\n'+help+'\nChoose')).toLowerCase();
      if(op==='exit')break;
      if(op==='status'){
        const r=await request({op});
        for(const j of r.jobs)console.log(j.job,count(j.examples),j.bytes,'B',j.canUndo?'undo available':j.canRedo?'redo available':'');
        console.log(r.totals.retainedBytes,'B with revisions, plus device and history memory');
        continue;
      }
      if(!['ask','teach','enable','undo','redo','save','forget','load'].includes(op))continue;
      const j=await select();if(!j){console.log('Unknown job.');continue;}
      const job=j.id;
      if(op==='ask'||op==='teach'){
        const items=[{job,text:await read('Item')}];
        const who=[j];
        if(jobs.length>1&&(await read('Add a second job? [y/N]')).toLowerCase()==='y'){
          const other=await select();if(!other||other.id===job)continue;
          items.push({job:other.id,text:await read('Second item')});who.push(other);
        }
        const keep=op==='ask'&&(await read('Add this question and advice to the study chat? [y/N]')).toLowerCase()==='y';
        const r=await request(op==='ask'?{op,items,keep}:{op,items});
        if(!r.ok){console.log(r.error);continue;}
        for(const [i,v]of r.votes.entries()){
          console.log(who[i].title);
          who[i].questions.forEach((q,f)=>console.log(q,v.answer[f]==='1'?'Yes':'No'));
          if(v.answer!==v.corrected)console.log('Optional learned correction suggested',show(v.corrected));
        }
        if(op==='ask')continue;
        const answers=[];
        for(const task of who){console.log('Your decisions for',task.title);
          const y=await pair(task);if(!y)break;answers.push(y);}
        const confirmed=answers.length===who.length;
        const result=await request(confirmed?{op:'confirm',answers,ticket:r.ticket}:{op:'cancel',ticket:r.ticket});
        console.log(result.ok?(confirmed?'Recorded your decisions.':'No lesson changed.'):result.error);
        continue;
      }
      if(op==='forget'&&(await read('Remove this job and both in-memory revisions? [y/N]')).toLowerCase()!=='y')continue;
      const r={op,job};
      if(op==='load'){
        const path=await read('Lesson file');
        r.approved=await read('Previously approved SHA-256');
        try{
          const f=statSync(path);
          if(!f.isFile()||f.size>40000)throw Error();
          r.data=readFileSync(path).toString('base64');
        }catch{console.log('Cannot read that lesson.');continue;}
      }
      const result=await request(r);
      if(!result.ok){console.log(result.error);continue;}
      if(op==='save'){
        console.log('The file holds this version only and contains recoverable example text. Keep it private.');
        const path=await read('New file name, or Enter to skip');
        if(!path)continue;
        try{
          writeFileSync(path,Buffer.from(result.data,'base64'),{flag:'wx',mode:0o600});
          console.log('Saved',result.bytes,'B. Keep this SHA-256 separately.\n'+result.approval);
        }catch{console.log('Could not create a new file. Existing files are left alone.');}
      }else console.log(op==='forget'?'Removed from memory. Saved files are unchanged.':count(result.examples)+' now active.');
    }
  }catch(e){if(e!==eof)throw e;}
  finally{rl.close();await request({op:'close'});}
}
