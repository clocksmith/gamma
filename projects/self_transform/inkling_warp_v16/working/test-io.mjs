// Extend the original synthetic GPU test with disk-backed concurrent branches.
import {mkdtempSync,openSync,unlinkSync,readSync,writeSync,rmdirSync,readdirSync,
        fstatSync,ftruncateSync} from 'node:fs';
import {join} from 'node:path';
const directory=mkdtempSync(join(process.cwd(),'inkling-history-'));
const fds=[];
let failed=false;
function scratch(dir){
  if(failed)throw Error('Disk unavailable');
  const name=join(dir,'owned.pages');
  const fd=openSync(name,'wx+',0o600);
  unlinkSync(name);
  fds.push(fd);
  return fd;
}
function received(row){
  return {...row,key:row.ticket,snapshot:row.snap.signature};
}
function entry(row){
  return {...row,ticket:row.key};
}

clear();
const newRoot=await next(null,88,89,90,91,92,93);
const role=await next(newRoot,1,2,3,4,5,6,7,8,9);
assert.throws(()=>role.snap.spill(directory,8));
await restore(role);
assert.throws(()=>role.snap.spill(directory,9));
const disk=role.snap.spill(directory,8,scratch);
assert.equal(disk.load('job1'),null);
assert.throws(()=>disk.load('../../unexpected'));
const refs=new Map();
const jobs=Array.from({length:20},(_,i)=>'job'+i);
for(let step=0;step<4;step++){
  for(let j=0;j<jobs.length;j++){
    const id=jobs[j];
    const earlier=disk.load(id);
    const parent=earlier?received(earlier):role;
    if(step){
      assert.equal(parent.snapshot,refs.get(id));
      assert.throws(()=>disk.load(id),/active/);
      assert.throws(()=>disk.drop(id),/active/);
    }else assert.equal(earlier,null);
    const fork=await next(parent,15+j+step);
    const recorded=await next(fork,31+j*2+step);
    if(earlier)earlier.snap.destroy();
    fork.snap.destroy();
    assert.throws(()=>disk.add(id,{...entry(recorded),ticket:role.key}));
    if(j===0&&step===0){
      failed=true;
      assert.throws(()=>disk.add(id,entry(recorded)),/Disk unavailable/);
      failed=false;
      assert.equal(disk.stats().written,0);
    }
    const detail=disk.add(id,entry(recorded));
    assert.equal(detail.segments,step+1);
    assert.equal(detail.signature,recorded.snapshot);
    refs.set(id,recorded.snapshot);
    assert.throws(()=>disk.add(id,entry(recorded)));
    recorded.snap.destroy();
    assert.equal(shelf.resident().slots,2);
    const loaded=received(disk.load(id));
    assert.equal(loaded.snapshot,refs.get(id));
    await restore(loaded);
    loaded.snap.destroy();
    clear();
  }
}
const last=received(disk.load(jobs[19]));
const overflow=await next(last,113);
assert.throws(()=>disk.add(jobs[19],entry(overflow)));
overflow.snap.destroy();
last.snap.destroy();
const single=Buffer.alloc(1);
for(const place of [0,fstatSync(fds[4]).size-1]){
  const fd=fds[4];
  const saved=uploads;
  readSync(fd,single,0,1,place);
  single[0]^=1;
  writeSync(fd,single,0,1,place);
  assert.throws(()=>disk.load(jobs[4]),/mismatch/);
  assert.equal(uploads,saved);
  single[0]^=1;
  writeSync(fd,single,0,1,place);
}
ftruncateSync(fds[2],3);
assert.throws(()=>disk.load(jobs[2]),/Incomplete/);
disk.drop(jobs[2]);
assert.equal(disk.load(jobs[2]),null);
assert.throws(()=>disk.drop(jobs[2]));
assert.throws(()=>fstatSync(fds[2]));
for(let j=jobs.length-1;j>=0;j--){
  if(j===2)continue;
  const restored=received(disk.load(jobs[j]));
  assert.equal(restored.snapshot,refs.get(jobs[j]));
  await restore(restored);
  restored.snap.destroy();
}
await restore(role);
await restore(newRoot);
const high=disk.stats();
assert.equal(high.writes,80);
assert.equal(high.peakFiles,20);
assert.equal(high.files,19);
assert.equal(high.segments,76);
const end=disk.close();
for(const k of ['files','segments','resident','idBytes','scratch'])assert.equal(end[k],0);
for(const fd of fds)assert.throws(()=>fstatSync(fd));
assert.deepEqual(readdirSync(directory),[]);
rmdirSync(directory);
assert.throws(()=>disk.load('job1'));
newRoot.snap.destroy();role.snap.destroy();
assert.equal(shelf.resident().slots,0);
console.log({jobs:jobs.length,loads:high.reads,appends:high.writes,open:end.files,after:shelf.resident().slots});
