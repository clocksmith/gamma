// The worker receives only the open payload. The parent checks existing services independently.
import assert from 'node:assert/strict';
import {execFileSync,spawn} from 'node:child_process';
import {readFileSync,existsSync,openSync,writeFileSync,mkdirSync,appendFileSync,statfsSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const [label,seq,...peers]=process.argv.slice(2);
assert(/^desk\d+$/.test(label)&&/^[0-3]+$/.test(seq));
assert(peers.every(p=>/^\d+$/.test(p)));
const jet=process.arch==='arm64',root=process.cwd(),out=resolve(root,label),home=process.env.HOME;
const gib=2**30;
const ctl=jet?['reploid-qwen35b-orin.service','reploid-bee-orin-split-2b.service']:['reploid-inkling-jupiter.service'];
const free=()=>Number(/MemAvailable:\s+(\d+)/.exec(readFileSync('/proc/meminfo','utf8'))[1])*1024;
const shell=(path,args)=>execFileSync(path,args,{encoding:'utf8',timeout:25000}).trim();
function clients(){
  assert(peers.every(p=>existsSync('/proc/'+p)));
  assert(shell('systemctl',['--user','is-active',...ctl]).split('\n').every(v=>v==='active'));
}
assert(free()>=(jet?19:50)*gib);
const fs=statfsSync('.');
assert(fs.bavail*fs.bsize>4*gib);
clients();
const duration=225;
let srv;
const bus=resolve(home,'deco/ouroboros/deco/mesh/tools/bus');
const pilot=resolve(home,'.local/share/deco/inkling-research');
if(!jet){
  const {BusServer}=await import(pathToFileURL(resolve(bus,'server.js')));
  const {createContext}=await import(pathToFileURL(resolve(bus,'bus.js')));
  const gate=JSON.parse(shell('node',[resolve(bus,'cli.js'),'host-gate','--path',root,'--min-free-gib','4',
    '--min-free-mem-gib','50','--max-gpu-vram-pct','85','--lease','gpu']));
  console.log({ok:gate.ok,lease:gate.lease?.state,load:gate.loadPerCore,memory:gate.availableMemGib});
  assert(gate.ok);
  srv=new BusServer(createContext(),()=>{},{...process.env,DECO_BUS_AGENT:'shell',DECO_BUS_NAME:'self-transform-device-astra-persistent-1'});
  srv.start({name:'st16-physical-gpu',version:'1'});
}
try{
  if(srv){
    const a=await srv.call('bus_lease',{name:'gpu',op:'take',minutes:duration+4,note:'Open CI desk, unmodified Doppler, '+label});
    assert(a.state==='held'&&a.holder?.sessionId===srv.session.sessionId);
    assert(shell(resolve(pilot,'preflight.sh'),['18']).includes('PREFLIGHT_OK'));
  }
  try{
    mkdirSync(out,{mode:0o700});
    const log=openSync(resolve(out,'gpu.log'),'wx');
    const node=jet? [process.env.LOADER,'--library-path',process.env.LIBS,'/usr/bin/node']:['/usr/bin/node'];
    const runner=['-n','10',...node,'study.mjs',out,seq,...peers];
    const child=spawn('nice',runner,{cwd:resolve(root,'worker/doppler'),stdio:['ignore',log,log]});
    console.log('start',label,child.pid,new Date().toISOString());
    const start=Date.now();
    let ticks=0,reason=null,min=free(),peak=0;
    const monitor=setInterval(()=>{
      try{
        const ram=free();
        min=Math.min(min,ram);
        const busy=Number(readFileSync(jet?'/sys/devices/platform/17000000.gpu/load':'/sys/class/drm/card1/device/gpu_busy_percent','utf8'));
        peak=Math.max(peak,busy);
        if(ticks++%20===0){
          clients();
          appendFileSync(resolve(out,'monitor.jsonl'),JSON.stringify({at:Date.now(),ram,busy,min,peak})+'\n');
          min=ram;peak=0;
        }
        assert(ram>(jet?3.5:32)*gib,'memory floor');
        if(!jet){
          const value=x=>Number(readFileSync('/sys/class/drm/card1/device/mem_info_gtt_'+x,'utf8'));
          assert(value('total')-value('used')>12*gib,'GTT floor');
        }
        assert(Date.now()-start<duration*60000,'time limit');
      }catch(e){reason=String(e);console.error('stop',reason);child.kill('SIGKILL');}
    },250);
    const rc=await new Promise((yes,no)=>{child.on('error',no);child.on('exit',(code,sig)=>yes(code??sig));})
      .finally(()=>clearInterval(monitor));
    console.log({rc,reason});clients();
    if(!jet)assert(shell(resolve(pilot,'preflight.sh'),['0']).includes('PREFLIGHT_OK'));
    assert(rc===0&&!reason);
    writeFileSync(resolve(out,'health'),'ok\n',{flag:'wx'});
  }finally{if(srv)console.log('release',(await srv.call('bus_lease',{name:'gpu',op:'release'})).state);}
}finally{if(srv)srv.stop();}
