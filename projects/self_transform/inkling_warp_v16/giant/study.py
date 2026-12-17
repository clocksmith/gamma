"""Run one existing Qwen checkpoint through a private local Unix socket, then release it."""
import ctypes
import http.client
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
import time
from hashlib import sha256

from prompts import compact, request, schedule, stamp

PIN='91a34d39bd72047636e60cd0eacb2c30c0c3c5a46ceeb8743bbd40bc23b5fed4'
MODEL=Path('/run/media/x/models/deco-evidence/qwen-economics-20261030/Qwen_Qwen3.6-35B-A3B-Q4_0.gguf')
WEIGHTS='52312daa5b2190c1f5723d33c3315c01c55af4206f6c6e6eb63f3d8dd52bb85e'
RUNTIME=Path.home()/'deco-scratch/st17-general/llama-b13000'
ENGINE='0cd57e0c5a5bcae0deb12504b47ee37ff2099459c2ad43a57098a62851bfcacc'
GPU=Path('/sys/class/drm/card1/device')
RULE='root ::= vote "\\n2." vote\nvote ::= " Yes" | " No"\n'
now=time.monotonic_ns


def expect(x,message):
    if not x:raise ValueError(message)


def state(pid,owner):
    def sizes(p):
        r=Path(f'/proc/{p}/status').read_text()
        return {k:int(n)*1024 for k,n in re.findall(r'^(VmRSS|VmHWM):\s+(\d+) kB',r,re.M)}
    def render(p):
        clients={}
        for path in Path(f'/proc/{p}/fdinfo').glob('*'):
            try:t=path.read_text()
            except FileNotFoundError:continue
            m=re.search(r'drm-client-id:\s+(\d+)',t)
            if m:clients[m[1]]=t
        s='\n'.join(clients.values())
        return {'engines':sum(int(n) for n in re.findall(r'drm-engine-\S+:\s+(\d+) ns',s)),
                'gtt':sum(int(n)*1024 for n in re.findall(r'drm-resident-gtt:\s+(\d+) KiB',s)),
                'vram':sum(int(n)*1024 for n in re.findall(r'drm-resident-vram:\s+(\d+) KiB',s))}
    return dict(child=sizes(pid),local=render(pid),provider=render(owner)['engines'],
                gtt=int((GPU/'mem_info_gtt_used').read_text()),
                free=int(re.search(r'MemAvailable:\s+(\d+) kB',Path('/proc/meminfo').read_text())[1])*1024)


def ask(path,route,values=None,timeout=240):
    con=http.client.HTTPConnection('localhost',timeout=timeout)
    try:
        con.sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        con.sock.settimeout(timeout)
        con.sock.connect(str(path))
        if values is not None:
            con.request('POST',route,body=compact(values),headers={'Content-Type':'application/json'})
        else:con.request('GET',route)
        reply=con.getresponse()
        raw=reply.read(2**22)
        if reply.status==503 and not values:return None
        expect(reply.status==200, f'server {reply.status} {raw[:165]!r}')
        return json.loads(raw)
    finally:con.close()


def sha(path):
    h=sha256()
    with path.open('rb') as f:
        while chunk:=f.read(4194304):h.update(chunk)
    return h.hexdigest()


def main(out,seq,peer):
    start=now()
    trial=seq=='0'
    assert seq in ('0','1') and not (out/'events.jsonl').exists()
    os.umask(0o077)
    path=out/'study.sock'
    assert len(str(path).encode())<104 and not path.exists()
    source=Path('closure.sha256').read_bytes()
    for line in source.decode().splitlines():
        h,s=line.split('  ')
        expect(sha(Path(s))==h,'source digest')
    pack=(out.parent/'inputs.json').read_bytes()
    expect(stamp(pack)==PIN,'input changed')
    book=json.loads(pack)
    def log(event,**kw):
        record=dict(event=event,at=time.time_ns()//1_000_000,elapsed=now()-start,**kw)
        with (out/'events.jsonl').open('ab') as f:f.write(compact(record))
    engine=RUNTIME/'llama-server'
    assert sha(engine)==ENGINE
    libhash={p.name:sha(p) for p in sorted(RUNTIME.glob('*.so*')) if p.is_file() and not p.is_symlink()}
    log('setup',source=stamp(source),sequence=seq,input=PIN,engine=ENGINE,libraries=libhash,
        expected=WEIGHTS,bytes=MODEL.stat().st_size,python=sys.version.split()[0])
    expect(MODEL.stat().st_size==20836243072 and sha(MODEL)==WEIGHTS,'checkpoint changed')
    log('verified')
    cmd=[str(engine),'-m',str(MODEL),'--host',str(path),'--offline','--no-ui','-np','1','-c','8192',
         '-b','1024','-ub','512','-ngl','all','--fit','off','--no-context-shift','-cram','4096','-t','8']
    parent=os.getpid()
    def guard():
        # An external guard can terminate our process. Never leave an unmanaged model server.
        libc=ctypes.CDLL(None)
        if libc.prctl(1,signal.SIGKILL,0,0,0)!=0 or os.getppid()!=parent:os._exit(87)
    print('[run-contract] run_name=larger_local pairs_input_spec=inputs.json resume_from=none resume_stage=none '
          'decode=greedy eval_dataset_paths=job_stream device=vulkan schedule=mixed_from_start runtime_mode=offline sweep_mode=live',flush=True)
    env={k:v for k,v in os.environ.items() if k in {'PATH','HOME','LANG','LC_ALL','XDG_RUNTIME_DIR','VK_ICD_FILENAMES','VK_DRIVER_FILES'}}
    env['LD_LIBRARY_PATH']=str(RUNTIME)
    with (out/'model.log').open('xb') as f:
        child=subprocess.Popen(cmd,env=env,stdin=subprocess.DEVNULL,stdout=f,stderr=f,preexec_fn=guard)
    try:
        boot=now()
        while now()-boot<360*10**9:
            if child.poll() is not None:raise RuntimeError('checkpoint server failed startup')
            if path.is_socket():
                try:
                    ok=ask(path,'/health',timeout=3)
                    if ok and ok.get('status')=='ok':break
                except (ConnectionError,TimeoutError,FileNotFoundError):pass
            time.sleep(.25)
        else:raise TimeoutError('checkpoint not ready')
        snap=state(child.pid,peer)
        expect(snap['local']['engines']>0 and snap['local']['vram']+snap['local']['gtt']>12*2**30,'require physical GPU offload')
        log('ready',options=cmd[5:],stage=now()-boot,**snap)
        run=list(schedule(book,trial))
        for n,(i,k) in enumerate(run):
            a=now()
            prompt,ids=request(book,i,k)
            start_engine=state(child.pid,peer)
            q=dict(prompt=prompt,n_predict=16,temperature=0,top_k=1,seed=12345,grammar=RULE,
                   cache_prompt=True,stream=False,n_probs=0)
            t=now()
            obj=ask(path,'/completion',q)
            end=now()
            answer=obj['content']
            m=re.fullmatch(' (Yes|No)\n2[.] (Yes|No)',answer)
            # A malformed answer is an observed error, never a reason to drop a task.
            votes=''.join('1' if v=='Yes' else '0' for v in m.groups()) if m else None
            stats=state(child.pid,peer)
            expect(not obj.get('truncated'),'context overflow')
            log('decision',i=i,arm=k,n=n,digest=stamp(prompt.encode()),examples=ids,answer=answer,
                votes=votes,wall=end-a,remote=end-t,timings=obj['timings'],
                tokens=obj.get('tokens_evaluated'),generated=obj.get('tokens_predicted'),
                cached=obj.get('tokens_cached'),reason=obj.get('stop_type'),
                before=start_engine['provider'],dispatch_before=start_engine['local']['engines'],**stats)
        log('done',count=len(run))
    finally:
        if child.poll() is None:
            child.terminate()
            try:child.wait(25)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        if path.is_socket():path.unlink()
        log('closed',status=child.returncode)
    expect(sha(MODEL)==WEIGHTS,'post-run checkpoint mismatch')
    log('complete',checkpoint=WEIGHTS)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    main(Path(sys.argv[1]),sys.argv[2],int(sys.argv[3]))
