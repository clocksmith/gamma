"""Compare the sixteen reconstructed prompt digests to the actual device inputs."""
import json
from demo_bytes import GPU,TOK,SOURCES
from recount import RAW,require,read


def report():
    r=read(RAW/'packed-demo.json')
    v=list(map(json.loads,(RAW/'device01/events.jsonl').read_bytes().splitlines()))
    item,=[x for x in v if x['event']=='parts']
    require(r['inputs']==item['inputs']==GPU and r['tokenizer']==TOK and r['sources']==SOURCES,'source')
    rows=[x for x in v if x.get('kind')=='code']
    plain={x['case']:x['length'] for x in rows if x['arm']=='fresh'}
    shots=[x for x in rows if x['arm']=='shots']
    require(r['full']==[x['prompt'] for x in shots] and len(r['full'])==len(plain)==16,'actual GPU tokens')
    require(all(x['length']-plain[x['case']]==r['extra'] for x in shots),'charge')
    require(r['decisions']==2304 and r['rejected']==r['bytes']==r['deflated']+40<=512,'encoding')
    print('# Lossless four-example transport\n')
    print('| Item | Count |')
    print('|---|---:|')
    for title,key in [('Original framed UTF-8 bytes','framed'),('Eight joined fields, bytes','joined'),
                      ('Compressed bytes','deflated'),('With header and SHA-256, bytes','bytes'),
                      ('Packing candidates','decisions'),('Single-byte changes rejected','rejected'),
                      ('Extra input tokens per request','extra')]:
        print(f"| {title} | {r[key]:,} |")
    print(f"| Prompt hashes equal to the physical device trace | {len(shots)}/16 |")
    print(f"\nPacket SHA-256 {r['payload']}. Header {r['header']}. zlib {r['versions'][1]}.")


if __name__=='__main__':
    report()
