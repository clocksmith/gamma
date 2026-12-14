"""Build an offline example using the actual five coefficients, row and table."""
from pathlib import Path
import sys,json,hashlib,html
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'generation'))
from pair_trace import packet,table,DIGEST

def build():
    page=(HERE/'source.html').read_text()
    record=json.loads((HERE.parent/'generation/trace.json').read_text())
    assert record['program']==list(packet())
    lut=table()
    assert len(lut)==1024
    c=(HERE.parent/'lifts/pair.c').read_text()
    code=c[c.index('static inline int32_t nearest'):c.index('static inline int channel')]
    for name,value in [('C_SOURCE',html.escape(code)),('PARAMETERS',json.dumps(list(packet()))),
                       ('TABLE',json.dumps(lut,separators=(',',':'))),('CHECKSUM',DIGEST),
                       ('EXAMPLE',json.dumps(record['apply'][0]))]:
        mark='@@'+name+'@@'
        assert page.count(mark)==1
        page=page.replace(mark,value)
    assert '@@' not in page
    return page

if __name__=='__main__':sys.stdout.write(build())
