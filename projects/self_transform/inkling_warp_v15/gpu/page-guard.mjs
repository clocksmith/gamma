import {execFileSync,spawn} from 'node:child_process';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {existsSync} from 'node:fs';
const home=process.env.HOME, bus=resolve(home,'deco/ouroboros/deco/mesh/tools/bus');
const {BusServer}=await import(pathToFileURL(resolve(bus,'server.js')));
const {createContext}=await import(pathToFileURL(resolve(bus,'bus.js')));
const [label,mode,p1,p2]=process.argv.slice(2);
if(!/^page[a-z0-9]+$/.test(label)||!['probe','trace'].includes(mode)||![p1,p2].every(v=>/^\d+$/.test(v)&&existsSync('/proc/'+v))) throw Error('args');
const gate=JSON.parse(execFileSync('node',[resolve(bus,'cli.js'),'host-gate','--path',process.cwd(),'--min-free-gib','4','--min-free-mem-gib','50','--max-gpu-vram-pct','85','--lease','gpu'],{encoding:'utf8'}));
console.log({ok:gate.ok,device:gate.gpuVramPct,memory:gate.availableMemGib,lease:gate.lease?.state});
if(!gate.ok)throw Error('gate');
const srv=new BusServer(createContext(),()=>{},{...process.env,DECO_BUS_AGENT:'shell',DECO_BUS_NAME:'self-transform-device-astra-persistent-1'});
srv.start({name:'st15-physical-gpu',version:'1'});
const t0=Date.now(),watch=resolve(home,'.local/share/deco/inkling-research/run-guarded.sh');
try{
 const a=await srv.call('bus_lease',{name:'gpu',op:'take',minutes:25,note:'ST15 guarded Doppler, full depth, '+label});
 if(a.state!=='held'||a.holder?.sessionId!==srv.session.sessionId)throw Error('lease');
 try{
   const secs=Math.floor(900-(Date.now()-t0)/1000);
   if(secs<5) throw Error('time');
   console.log(mode,new Date().toISOString(),secs);
   const child=spawn(watch,['17','../../'+label+'/gpu.log','--','nice','-n','10','node','paged.mjs',mode,'../../'+label,p1,p2],{stdio:'inherit',detached:true});
   const timeout=setTimeout(()=>{if(child.exitCode===null)process.kill(-child.pid,'SIGTERM')},secs*1000);
   await new Promise((yes,no)=>{
     child.on('error',no);child.on('exit',(rc,sig)=>rc===0?yes():no(Error('exit '+rc+' '+sig)));
   }).finally(()=>clearTimeout(timeout));
 }finally{console.log('release',(await srv.call('bus_lease',{name:'gpu',op:'release'})).state)}
}finally{srv.stop()}
