"""Independent array arithmetic for differential checks of sampled histories."""
import numpy as np

LABELS=('bf16-difference','bf16-replace','bf16-snap','fp16-difference','fp16-replace','fp16-snap',
        'fp32-difference','fp32-replace','fp32-snap','fp32-difference-idle','fp32-replace-idle','fp32-repair')
TAGS='HCVD'


def project(x):
    bits=x.view('<u4')
    hi=bits>>16
    low=bits&65535
    return ((hi+((low>32768)|((low==32768)&((hi&1)==1))))<<16).view('<f4')


def install(x,d):
    return np.where(d==0,x,x+d)


def repair(q,d):
    """Reference only. Derive the directly installed image from x in FP64."""
    x=(q.astype('<u4')<<16).view('<f4')
    y=install(x,d)
    fail=(project(install(y,-d)).view('u4')!=x.view('u4'))
    if fail.any():
        step=d[fail].astype('d')
        e=np.maximum(np.frexp(np.abs(step))[1]-1,-64)
        unit=np.exp2(e-22)
        anchor=np.rint(step/unit)*unit
        offset=514+4*((e+127-13)*128-1-(q[fail]&32767))
        y[fail]=(anchor+np.copysign(offset*unit,x[fail])).astype('f4')
    return y


def reference(x,packets,row,path):
    changes=[]
    for f in packets:
        axes=f[:12288].reshape(4,3072)
        scalars=f[12288:].reshape(2304,4)[row]
        z=np.zeros(3072,'f4')
        for k,v in zip(axes,scalars,strict=True):z=z+k*v
        changes.append(z)
    def delta(name):
        q=np.zeros(3072,'f4')
        for k,z in zip(TAGS,changes,strict=True):
            if k in name:q=q+z
        return q
    source=(x.astype('<u4')<<16).view('<f4')
    for arm in LABELS:
        last=''
        w=source
        for tag in path:
            if arm.endswith('repair'):
                w=repair(x,delta(tag))   # clean target, independent of the driver
            else:
                a,b=(set(last)-set(tag),set(tag)-set(last)) if 'difference' in arm else (last,tag)
                q=install(w,-delta(a))
                w=install(project(q) if 'snap' in arm else q,delta(b))
                if arm.startswith('bf16') or (not tag and (arm.startswith('fp16') or 'idle' in arm)):
                    w=project(w)
            if arm.startswith('fp16') and tag:
                word=w.astype('f2')
                w=word.astype('f4')
                yield word.view('u2').astype('u4')
            elif arm.startswith('fp32'):
                yield w.view('u4')
            else:
                yield w.view('u4')>>16
            last=tag
