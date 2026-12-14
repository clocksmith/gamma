"""Independent CPU payload audit with NumPy only. Never store any adapter weights."""
from pathlib import Path
from urllib.request import urlopen,Request
import hashlib, json, re, struct, sys, time, urllib.error, http.client
import numpy as np

def need(ok,why):
    if not ok:
        raise ValueError(why)

def read_blob(pin,key,want):
    length=pin['files'][key]['size']
    need(0<length<150_000_000,'invalid byte count')
    url='https://huggingface.co/{}/{}/{}/{}'.format(pin['name'],'raw' if key.endswith('.json') else 'resolve',pin['commit'],key)
    for attempt in (1,2,3):
        try:
            with urlopen(Request(url,headers={'Accept-Encoding':'identity'}),timeout=90) as response:
                need(response.status==200 and response.geturl().startswith('https://'),'incomplete response')
                buf=response.read(length)
                need(len(buf)==length and response.read(1)==b'','file length')
            need(hashlib.sha256(buf).hexdigest()==want,'unverified payload')
            return buf
        except (OSError,urllib.error.URLError,http.client.HTTPException) as exc:
            if attempt==3:
                raise IOError(type(exc).__name__) from None

def load_tensor(payload,descriptor):
    offset,end=descriptor['data_offsets']
    dt={'F32':'<f4','BF16':'<u2'}[descriptor['dtype']]
    view=np.frombuffer(payload[offset:end],dtype=dt).reshape(descriptor['shape'])
    if descriptor['dtype']=='BF16':
        view=(view.astype('<u4')<<16).view('<f4')
    need(np.isfinite(view).all(),'nonfinite')
    return view.astype(np.float64)

def spectrum(a,b,gain):
    # Nonzero singular values survive multiplication by the two orthonormal bases.
    left=np.linalg.qr(b,mode='r')
    right=np.linalg.qr(a.T,mode='r')
    return np.linalg.svd((left@right.T)*gain,compute_uv=False)

def process(pin,info):
    result=dict(repo=pin['name'],commit=pin['commit'])
    if not info['attention_only'] or info['experts'] or info['targets']!=info['mapped']:
        return dict(result,status='excluded')
    cfg=json.loads(read_blob(pin,'adapter_config.json',info['config_sha']))
    gain=cfg['lora_alpha']/cfg['r']
    need(cfg['r']==info['rank'] and gain==info['alpha']/info['rank'],'rank or scaling mismatch')
    key='adapter_model.safetensors'
    sha=pin['files'][key]['sha256']
    buf=read_blob(pin,key,sha)
    n=struct.unpack('<Q',buf[:8])[0]
    need(n==info['header_bytes'] and hashlib.sha256(buf[8:8+n]).hexdigest()==info['header_sha'],'bad descriptor')
    header=json.loads(buf[8:8+n])
    header.pop('__metadata__',None)
    need(len(header)==2*info['targets'],'missing pair')
    body=memoryview(buf)[8+n:]
    by_name={}
    for name,entry in header.items():
        m=re.fullmatch(r'(?:base_model\.model\.model\.)?language_model\.layers\.(\d+)\.(self_attn\..+)\.lora_(A|B)\.weight',name)
        need(m is not None,'unsupported target')
        layer,module,side=m.groups()
        expected=info['groups'][module]
        need(int(layer) in expected['layers'] and expected[side]==entry['shape'],'wrong dimensions')
        pair=by_name.setdefault(f'model.layers.{layer}.{module}.weight',{})
        need(side not in pair,'duplicate factor')
        pair[side]=entry
    need(len(by_name)==info['targets'],'count mismatch')
    values={}
    for site,pair in sorted(by_name.items()):
        a,b=(load_tensor(body,pair[side]) for side in 'AB')
        s=spectrum(a,b,gain)
        need(len(s)==min(cfg['r'],a.shape[1],b.shape[0]) and np.isfinite(s).all(),'invalid spectrum')
        values[site]=s.tolist()
    return dict(result,status='audited',file_sha=sha,file_bytes=len(buf),singular=values)

def test():
    rng=np.random.default_rng(157)
    for k in [16,32,64]:
        a=rng.normal(size=(k,93))
        b=rng.normal(size=(84,k))
        b[:,0]=0.
        x=np.linalg.svd((b@a)*2.,compute_uv=False)
        np.testing.assert_allclose(x[:k],spectrum(a,b,2.),rtol=1e-10,atol=1e-11)
        np.testing.assert_allclose(x[k:],0.,atol=1e-11)
    a=rng.normal(size=(32,93))
    b=rng.normal(size=(24,32))
    small=spectrum(a,b,2.)
    need(len(small)==24,'rectangular sink spectrum')
    np.testing.assert_allclose(small,np.linalg.svd(2.*b@a,compute_uv=False),rtol=1e-10,atol=1e-11)
    b=np.array([0,0x3f80,0xc000,0x3e80],dtype='<u2')
    got=load_tensor(memoryview(b).cast('B'),dict(dtype='BF16',shape=[2,2],data_offsets=[0,8]))
    np.testing.assert_array_equal(got,[[0.,1.],[-2.,.25]])
    print('Four spectra and a BF16 conversion verified.')

def main():
    if sys.argv[1:]==['--test']:
        return test()
    need(sys.argv[1:]==['--public-factors'],'explicit opt-in required')
    meta=Path('../peft_check')
    pins=json.loads((meta/'pins.json').read_bytes())
    rows=json.loads((meta/'results.json').read_bytes())['rows']
    need(len(pins)==11,'roster size')
    path=Path('spectra')
    path.mkdir(exist_ok=True)
    for j,(p,info) in enumerate(zip(pins,rows,strict=True),1):
        need((p['name'],p['commit'])==(info['repo'],info['commit']),'revision')
        item=path/f'{j:02d}.json'
        if item.exists():
            continue
        t0=time.monotonic()
        record=process(p,info)
        with item.open('x') as f:
            json.dump(record,f,indent=2,allow_nan=False,sort_keys=True)
            f.write('\n')
        print(j,record['status'],len(record.get('singular',{})),round(time.monotonic()-t0,2),flush=True)

if __name__=='__main__':
    main()
