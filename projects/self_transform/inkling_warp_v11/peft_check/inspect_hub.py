"""Fetch only versioned configurations and exact safetensors descriptor ranges."""
import json, re, struct, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import quote

HUB = 'https://huggingface.co'
def metadata(url, limit=2**21):
    with urlopen(Request(url,headers={'Accept-Encoding':'identity'}), timeout=25) as response:
        data=response.read(limit+1)
        if len(data)>limit:raise ValueError('metadata too large')
        return data

def read_prefix(url,count,size):
    req=Request(url,headers={'Range':f'bytes=0-{count-1}', 'Accept-Encoding':'identity'})
    with urlopen(req,timeout=35) as response:
        if response.status!=206 or response.getheader('Content-Range')!=f'bytes 0-{count-1}/{size}':
            raise ValueError('server did not honor exact header range')
        data=response.read(count)
        if len(data)!=count:raise ValueError('truncated prefix')
        return data

def freeze(name):
    repo=json.loads(metadata(f'{HUB}/api/models/{name}?blobs=true'))
    sha=repo['sha']
    if not re.fullmatch('[0-9a-f]{40}',sha):raise ValueError('pin')
    return dict(name=name,commit=sha,files={x['rfilename']:{'size':x['size'],'sha256':x.get('lfs',{}).get('sha256')} for x in repo['siblings'] if x['rfilename'] in ('adapter_config.json','adapter_model.safetensors')})

def save(pin):
    name=pin['name']
    root=Path(sys.argv[1])/name
    root.mkdir(exist_ok=True,parents=True)
    for key,spec in pin['files'].items():
        dest=root/(key.replace('/','__')+'.json')
        if dest.is_file():continue
        obj=f'{HUB}/{name}'
        path=f"{pin['commit']}/{quote(key)}"
        if key.endswith('.json'):
            data=metadata(f'{obj}/raw/{path}')
            assert len(data)==spec['size']
        else:
            if not key.endswith('adapter_model.safetensors'):continue
            url=f'{obj}/resolve/{path}'
            n=struct.unpack('<Q',read_prefix(url,8,spec['size']))[0]
            if not (2<n<=8*1024**2 and n+8<spec['size']):raise ValueError('unsafe count')
            header=read_prefix(url+'?download=true',n+8,spec['size'])
            assert struct.unpack('<Q',header[:8])[0]==n
            data=header[8:]
        json.loads(data)
        dest.write_bytes(data)
        print(name,key,len(data),flush=True)

if __name__=='__main__':
    if sys.argv[1:]==['--pin']:
        assert not Path('pins.json').exists()
        with ThreadPoolExecutor(3) as pool:
            pins=list(pool.map(freeze,json.loads(Path('models.json').read_text())))
        Path('pins.json').write_text(json.dumps(pins,indent=2)+'\n')
    else:
        assert len(sys.argv)==2
        with ThreadPoolExecutor(3) as pool:
            for result in pool.map(save,json.loads(Path('pins.json').read_text())):pass
