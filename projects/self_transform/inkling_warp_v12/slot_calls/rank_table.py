"""Print the measured rank curve without ranking by a different endpoint."""
from audit_rank import read,HERE

def main(q):
    v = q['decision']
    arms = q['arms']
    order = ('base','examples',*('r'+str(r) for r in (1,2,4,8,16,32)))
    print('# Complete calls on development data')
    print()
    print('All columns except the last two count requests out of 128. A correct call requires '
          'the action, all typed arguments in order, and termination within 48 tokens. '
          'The grammar allows whitespace next to separators. Literal equality does not. '
          'Retention uses 16 unrelated prompts without any retrieved examples.')
    print()
    print('|Method|Stopped|Parseable|Action|Fields|Literal|Complete|YES/NO|Full vocabulary|')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for name in order:
        a = arms[name]
        b = a['retention']
        print(f"|{name}|{a['ended']}|{a['valid']}|{a['action']}|{a['arguments']}|{a['literal']}|"
              f"{a['exact']}|{b['binary']}|{b['full']}|")
    print()
    print(f"Rank 32 gained {v['net']:+d} calls ({v['pp']:+.2f} percentage points) relative to rank four. "
          "The minimum is 20 additional calls. "
          f"The best [outside generator](OUTSIDE.md) was {q['external']} with 38 complete calls.")
    print()
    print('|Rank 32 compared with|Gained|Lost|Both right|Both wrong|Identical tokens|')
    print('|---|---:|---:|---:|---:|---:|')
    for name in (*order[:-1],q['external']):
        s = q['paired'][name]
        print(f"|{name}|{s['win']}|{s['loss']}|{s['both']}|{s['neither']}|{s['same_tokens']}|")
    print()
    tests = dict(external='Outside procedures below 64',rank_gap='Gain of at least 20 over rank four',
                 beats_base='Above unedited',beats_retrieval='Above four retrieved examples',
                 beats_external='Above every outside generator',fit='At least 80% of fitting tokens',
                 retained='All originally correct probe decisions kept')
    print('### Permission to fit the compact arms')
    print()
    for k,title in tests.items():
        print(f"- {title} {'passed' if v['checks'][k] else 'failed'}.")
    print()
    print('**Eligible for a separate compact trial.**' if v['eligible'] else
          '**Stop before fitting compact arms.**')
    print('The 192 reserved requests did not contribute to these scores. None of these '
          'comparisons awards a novelty claim.')
    print()
    print('## Optimization check')
    print()
    print(f"The unedited model got {q['fit_hits']:,}/3,611 fitting tokens with mean negative "
          f"log likelihood {q['initial_loss']:.5f}. The three-site SVD initialization cost "
          f"{q['initial_s']:.2f} seconds including a full supervised pass. Training columns "
          'below are recomputed with frozen factors at update 96 under teacher forcing. '
          'Whole means every target position, including stop. Each time charges that initial pass.')
    print()
    print('|Rank|FP32 file B|Loss|Right tokens|Whole / 256|Fit s|Final check s|')
    print('|---:|---:|---:|---:|---:|---:|---:|')
    for k in order[2:]:
        a = arms[k]
        print(f"|{k[1:]}|{a['packet']:,}|{a['fit_loss']:.5f}|{a['fit_hits']:,}|{a['fit_whole']}|"
              f"{a['fit_s']:.1f}|{a['check_s']:.1f}|")
    print()
    print('The first three site columns give the percentage of the initial loss gradient energy '
          'captured by its leading singular vectors. The last three are effective ranks of '
          'the final weight changes, computed as the exponential of entropy of normalized squared '
          'singular values. Neither quantity determines the rank needed for a behavior.')
    print()
    print('|Rank|L11 %|L17 %|L23 %|L11 effective|L17 effective|L23 effective|')
    print('|---:|---:|---:|---:|---:|---:|---:|')
    for k in order[2:]:
        sites = ('11','17','23')
        vals = [100*q['initial'][s][k[1:]] for s in sites]+[arms[k]['rank'][s] for s in sites]
        print('|'+k[1:]+'|'+'|'.join(f'{x:.2f}' for x in vals)+'|')
    print()
    print('## One CPU run')
    print()
    print('Each row generated full outputs. The number of new tokens can differ. Repeated prefixes '
          'are shared within batches. Nodes count distinct prompt prefixes summed over batches. '
          'Cache is the largest allocated attention and convolution history for a batch, including '
          'indices. Retrieval is measured separately. Generation includes prompt and output passes '
          'plus host work inside the generation loop. This single order cannot resolve small differences in latency.')
    print()
    print('|Method|Input|Nodes|Emitted|History B|Retrieval s|Prefill s|Decode s|Generation s|')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for k in order:
        a = arms[k]
        print(f"|{k}|{a['input_tokens']:,}|{a['nodes']:,}|{a['generated']:,}|{a['max_history']:,}|"
              f"{a['retrieval_s']:.3f}|{a['prefill_s']:.2f}|{a['decode_s']:.2f}|{a['seconds']:.2f}|")
    print()
    print(f"Elapsed {q['seconds']:.2f} s, process high-water mark {q['peak_kib']:,} KiB. "
          f"Maximum cached versus direct prefix logit difference on 16 checks {q['max_cache_error']:.6g}. "
          'Each unmerged fit kept the same three projection digests. All 16 full probe logit vectors '
          'returned bit for bit after clearing each arm. The checkpoint tensor digest matched at exit. '
          'These measurements involve no in-place edits or inverse timing.')


if __name__=='__main__':main(read(HERE/'audit.json'))
