"""Public data only. Refuse unexpected lengths and digests. No Hub code, account or executable weights."""
from pathlib import Path
import json,hashlib,subprocess,sys,time
from shutil import disk_usage

def require(ok,why):
    if not ok:raise ValueError(why)


def fetch(repository,filename,path,n,digest):
    if path.exists():
        require(path.stat().st_size<=n,'prior length')
        with path.open('rb') as f: require(hashlib.file_digest(f,'sha256').hexdigest()==digest,'file hash')
        return
    partial=path.with_suffix(path.suffix+'.part')
    require(not partial.exists(),'leftover part')
    require(disk_usage(path.parent).free>n+(12<<30),'space')
    url='https://huggingface.co/'+repository['name']+'/resolve/'+repository['commit']+'/'+filename
    begin=time.monotonic()
    subprocess.run(['curl','-qfsSL','--proto','=https','--proto-redir','=https','--connect-timeout','20',
        '--max-filesize',str(n),'--retry','2','--max-time','3600','--limit-rate','16M',url,'-o',str(partial)],check=True)
    with partial.open('rb') as f:require(hashlib.file_digest(f,'sha256').hexdigest()==digest,'file hash')
    partial.rename(path)
    print(json.dumps(dict(file=path.name,bytes=path.stat().st_size,sha=digest,seconds=time.monotonic()-begin)),flush=True)


if __name__=='__main__':
    if len(sys.argv)!=2:raise ValueError('directory')
    folder=Path(sys.argv[1])
    folder.mkdir(exist_ok=True)
    for q in json.loads(Path('languages.json').read_bytes()):
        fetch(q,'adapter_config.json',folder/(q['label']+'.config'),65536,q['config'])
        fetch(q,'adapter_model.safetensors',folder/(q['label']+'.safetensors'),q['size'],q['sha'])
