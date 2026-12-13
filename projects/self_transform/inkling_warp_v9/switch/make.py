from pathlib import Path
from math import sqrt
src=Path('bundle.wgsl').read_text()
assert src.count('17u*')==1
Path('bundle_conjugate.wgsl').write_text(src.replace('17u*','27u*'))
primes=[i for i in range(2,312) if all(i%j for j in range(2,int(sqrt(i))+1))]
def fract(p,n):return int((p**(1/n)%1)*2**32)
def words(n):return ','.join(f'0x{fract(i,n):08x}u' for i in primes[:8 if n==2 else 64])
shader=Path('hash.in').read_text().replace('INIT',words(2)).replace('CONSTANTS',words(3))
Path('merkle_sha256.wgsl').write_text(shader)
