"""Derived from the independently checked score report and pipe events."""
import json,statistics,math
from pathlib import Path
from judge_hybrid import WALK,check,read,need

d=Path('hybrid-run')
cpu=Path('../generation')
q=check(d,cpu/'functions-run',cpu)
need(q==read('hybrid-outcome.json'),'verdict')
s=read(d/'provision.json')['setup']
end=read(d/'closing.json')
device=end['transfers']
tags={'base':'Base','rank4':'Rank four','q2':'Two-bit rank one','sibling':'Sibling turn and waves','cross':'Cross-group turn and waves'}
print('# Software Doppler projections inside the full CPU model\n')
print('A changed generation is any request where the ordered output token digest differed from CPU. '
      'Scoring uses 324 integer pairs for each function. The two factual score columns count changed '
      'unrestricted first tokens and changed yes/no answers among 16. The maximum error is over both alternatives on all probes.\n')
print('| Method | CPU /8 | Hybrid /8 | Changed generations | First tokens | Answers | Max error | Tokens | Prefill s | Decode s | KV and history B |')
print('|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|')
for name,label in tags.items():
    item=q['outcomes'][name]
    work=read(d/(name+'.json'))['work']
    print('| %s | %d | %d | %d | %d | %d | %.8f | %d | %.2f | %.2f | %d |'%(
        label,item['cpu'],item['device'],len(item['changed']),item['first_changed'],
        item['answer_changed'],item['absolute'],item['tokens'],work['prefill_s'],work['decode_s'],work['cache_bytes']))
print('\n## Removing the first program\n')
print('A is the learned sibling edit, B the cross-group control, C the three real shears. Each row uses a fresh prefill for '
      'the eight function requests and 16 factual prompts. Repeated states require identical next-token scores on both sets. '
      'Switch time below is the full pipe round trip on software Vulkan. It excludes the two subsequent model calls.\n')
print('| From | To | Wall ms | Worker ms | Score check |')
print('|:--|:--|--:|--:|:--|')
seen=set()
wall=[]
for j,label in enumerate(WALK):
    x=read(d/f'step-{j:02}.json')
    if j:
        r=x['move']
        wall.append(r['seconds']*1000)
        print('| %s | %s | %.2f | %.2f | %s |'%(r['before'] or 'Base',label or 'Base',wall[-1],
                r['total_ms'],'Exact repeat' if label in seen else 'First observation'))
    seen.add(label)
for arm in ('sibling','cross'):
    m=read(d/(arm+'.json'))
    wall.extend(m[k]['seconds']*1000 for k in ('move','undo'))
need(len(wall)==q['switches'],'move count')
print('\nCounting the additional two installs and two removals for generation, the %d changes took %.2f ms median, %.2f ms p90 and %.2f ms maximum. '
      'All destination trees matched. The server streamed the closing flat hash separately.\n'%(
      len(wall),statistics.median(wall),sorted(wall)[math.ceil(.9*len(wall))-1],max(wall)))
print('## Session costs\n')
print('The instrumented model made %d projection calls for %d rows, spending %.2f s in synchronous projection calls. '
      'Wall time for the model session was %.2f s. Registration took %.2f s of the %.2f s projection handoff, including LoRA upload. '
      'Host process peak was %.3f GiB, excluding the Node worker.\n'%(q['calls'],device['rows'],device['product_s'],
          q['session_s'],s['digests']['seconds'],s['seconds'],end['rss']/1048576))
print('| Allocation or traffic | Bytes |')
print('|:--|--:|')
for name,n in [
    ('Authoritative FP32 weights at three sites',s['upload_bytes']),
    ('Host weight backup after handoff',s['backup_weight_bytes']),
    ('Three program files',device['bound']['packetBytes']),
    ('Digest reference values',device['bound']['refs']),
    ('Command and tree buffers',q['command_and_trees']),
    ('Input staging and output readback allocations',q['workspace']),
    ('Unmerged rank-one FP32 factors',s['attached']['q2']['bytes']),
    ('Unmerged rank-four FP32 factors',s['attached']['rank4']['bytes']),
    ('Readback per weight transition',device['bound']['returnBytes']),
    ('Total host to worker',q['transfer_in']),
    ('Total worker to host',q['transfer_out'])]:
    print('| %s | %d |'%(name,n))
print('\nTraffic includes framing. The device status and roots are only part of the worker response. '
      'These entries are individual sizes, not an estimate of peak VRAM. The totals exclude internal driver, buffer-pool and allocator overhead. '
      'The execution used Mesa software Vulkan throughout.')
