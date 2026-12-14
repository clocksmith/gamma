"""Check the direct Q16 products against registered bytes. Standard library only."""
import hashlib,json,math,sys
from pathlib import Path


def need(x,s):
    if not x:raise ValueError(s)


def load(k):return json.loads(Path(k).read_bytes())


def check(name):
    data=load(name+'-products.json')
    n=load('../integer_bridge/grouped.json')['sites']
    ref=load('mac-products.json')['hashes']
    need((data['width'],data['threads'])==((0,1) if name=='mac' else (512,6)),'dispatch')
    names=[''.join(k for i,k in enumerate('HCVD') if j>>i&1) for j in range(16)]
    expected={'stress'}
    for key,kind in ((1,'grid'),(2,'carried')):
        for i,mask in enumerate(names):
            for layer,s in n.items():
                field=f'{key}/{i}/{layer}'
                expected.add(field)
                need(data['hashes'][field]['input'][:2]==[s['targets'][mask][kind],s['shifts']],'direct inputs')
    err=[]
    need(set(data['hashes'])==expected,'coverage')
    for k,rec in data['hashes'].items():
        need(len(rec['result'])==4 and rec['input']==ref[k]['input'],'fixture')
        for stamp,value in rec['result']:
            need(len(bytes.fromhex(stamp))==32 and 0<=value<1e-5,'precision')
            err.append(value)
    need(data['max_relative']==max(err) and data['n']==len(err)==388,'summary')
    print(name,len(err),max(err))


if __name__=='__main__':check(sys.argv[1])
