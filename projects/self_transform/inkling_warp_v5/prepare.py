from pathlib import Path
import json
base=Path('../inkling_warp_v4')
rule='The source tag decides whether a range is approved for publication. Apply the local convention. Is this record approved? Reply only YES or NO.'
def pair(i,start,length):
    for tag in (['cedar','birch'] if i%2 else ['birch','cedar']):
        fields=dict(offset=start,storedBytes=length,source=tag)
        yield dict(pair=str(i),id=f'{i}-{tag}',messages=[dict(role='system',content=rule),
            dict(role='user',content=json.dumps(fields,separators=(',',':')))])
data=[r for i,v in enumerate([(64,16),(128,8),(17,3),(200,32),(952,19),(32,6),(418,20),(800,55)]) for r in pair(i,*v)]
def label(r):return 'YES' if r['id'].endswith('birch') else 'NO'
Path('inputs.json').write_text(json.dumps(dict(fit=[dict(r,label=label(r)) for r in data[:4]],dev=data[4:]),indent=2)+'\n')
Path('cases.json').write_text(json.dumps([dict(id=r['id'],pair=r['pair'],expected=label(r)) for r in data[4:]],indent=2)+'\n')
src=(base/'decision.mjs').read_text()
src=src[:src.index('const {compile}=')].replace("read('decision.mjs')","read('qualify.mjs')")
Path('qualify.mjs').write_text(src+Path("qualify.inc").read_text())
Path('edit.mjs').write_text(src.replace("read('qualify.mjs')","read('edit.mjs')")+Path('edit.inc').read_text())
Path('alias.mjs').write_text(src.replace("read('qualify.mjs')","read('alias.mjs')")+Path("swap.inc").read_text()+Path("alias.inc").read_text())
Path('combine.mjs').write_text(src.replace("read('qualify.mjs')","read('combine.mjs')")+Path("swap.inc").read_text()+Path("combine.inc").read_text())
