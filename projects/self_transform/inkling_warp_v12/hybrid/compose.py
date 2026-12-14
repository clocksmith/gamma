"""Build the GQA variant of the pinned device session in scratch, never in Doppler."""
import hashlib
from pathlib import Path
src=Path('device12.mjs').read_bytes()
assert hashlib.sha256(src).hexdigest()=='d13f84dae36d4d7e30af5bcf5137483e280c3ada04675aa602a2aab54ee0faf3'
s=src.decode()
for a,b in (('./parse12.mjs','./program_gqa.mjs'),('rows*6','rows*8'),
            ('a1860b256ce65ba8683bb1e43be21fc56a6a906fafa607363842a22f9fe7d844',
             '589281463addc485b45eef9e534d037131c04c3ebe2ebb5d3970725a7b284501')):
    assert s.count(a)==1
    s=s.replace(a,b)
Path('session.mjs').write_text(s)
