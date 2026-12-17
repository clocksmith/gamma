// Script the terminal with fictional input. Only throwaway files are created.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdtempSync,statSync,readFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
const test=fileURLToPath(new URL('./test.mjs',import.meta.url));
const root=mkdtempSync(join(tmpdir(),'inkling-cli-'));
const file=join(root,'studio.lesson');
const run=commands=>execFileSync(process.execPath,[test,...process.argv.slice(2,4),'interactive'],{
  input:['studio','prints','Open studio desk','Is this a pickup?','Add a backing board?','',...commands].join('\n')+'\n',
  encoding:'utf8',timeout:30000});
try{
  const draft='They want the orange print shipped tomorrow, already framed.';
  const asked='Can I pick up the unframed edition?';
  const a=run(['teach','prints',draft,'skip','teach','prints',draft,'no','yes','status',
    'undo','prints','redo','prints','save','prints',file,'save','prints',file,'exit']);
  for(const text of ['No lesson changed.','Recorded your decisions.','prints 1 example',
      '0 examples now active.','1 example now active.','Existing files are left alone.'])assert(a.includes(text),text);
  const hash=createHash('sha256').update(readFileSync(file)).digest('hex');
  assert(a.includes(hash));
  assert.equal(statSync(file).mode&0o777,0o600);
  const b=run(['load','prints',file,'0'.repeat(64),'load','prints',file,hash,'ask','prints',asked,'y',
     'forget','prints','y','ask','prints',asked,'n','enable','prints','teach','prints',draft]);
  for(const text of ['Lesson digest mismatch.','1 example now active.','Removed from memory.','Job unavailable.','0 examples now active.'])assert(b.includes(text),text);
  assert(!b.includes('Recorded your decisions.'));
  console.log('Terminal save, refusal to overwrite, approval, recall, removal, cancellation at EOF passed.');
}finally{
  rmSync(root,{recursive:true,force:true});
}
