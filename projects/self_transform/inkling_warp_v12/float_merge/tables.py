"""Render state summaries and an exhaustive per-projection table."""
import json,math
from pathlib import Path

r=json.loads(Path("summary.json").read_text())
m=json.loads(Path("measured.json").read_text())['states']
print("""# Arithmetic on promoted Inkling weights

Raw is the number of original words missed by ordinary subtraction. Snap additionally rounds to the BF16 source alphabet. Stream bytes include an eight-byte length only for a nonempty matrix. Both the stream and the local rule return every starting word. RMS measures displacement from the conventional FP32 merge. Grid uses a displacement rounded to steps of 2⁻²³. See [packet IDs](PLAN.md) and [definition of the local rule](PROOF.md).

| State | Raw | Snap | Ambiguous words | Index bits | Stream bytes | Local RMS | Grid RMS | Local max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|""")
for j in r['rows']:
    print('| {state} | {raw:,} | {snap} | {ambiguity} | {side_bits} | {recovery_B} |'.format(**j),
          '%.4g | %.4g | %.4g |'%(math.sqrt(j['repair_ss']/j['restored']),math.sqrt(j['grid_ss']/j['restored']),j['repair_max']))
print("""
## Per site

Each row has 7,077,888 original words. All 45 direct, repaired, inverse and stream digests are in [measured.json](measured.json). The empty stream is identified by its length being zero.

| State | Layer | Raw | Snap | Index bits | Local RMS | Grid RMS | Local max | Largest shift |
|---|---:|---:|---:|---:|---:|---:|---:|---:|""")
for j in r['rows']:
    t=j['state']
    for l,z in m[t].items():
        print('|',t,'|',l,'| {raw:,} | {snap} | {side_bits} |'.format(**z),
              '%.4g | %.4g | %.4g | %.4g |'%(math.sqrt(z['repair_ss']/z['count']),math.sqrt(z['grid_ss']/z['count']),z['repair_max'],z['peak_shift']))
