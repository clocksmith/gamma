"""Independently account for word recovery, first actions, complete commands and factual drift."""
from pathlib import Path
from live_grade import grade,read,require,judge
from statistics import median
import sys


def table(head,body):
    def line(cells):print('| '+' | '.join(map(str,cells))+' |')
    line(head)
    line(['---']+['---:']*(len(head)-1))
    for row in body:line(row)
    print()


def present(home,evidence):
    r=grade(home,evidence)
    require(read(home/'verdict.json')==r,'scorer replay')
    names=list(r['decisions'])
    d=r['decisions']
    hist={k:read(home/(k+'.json')) for k in names}
    tests=r['tests']
    print('# A full-model check on two single-array encoders\n')
    print('Each method saw all 12 pairs of tool histories and all 16 factual questions. All outputs were scored offline. The model executed no tool. A full response needs the exact command including its end on an advancing report, or the first text token on a stalled one. Text quality beyond that first decision is unmeasured. The last three rules classify the need to proceed without generating the command. Only the field rule has a parser for the authored progress indicator.\n')
    def line(k,z):
        return [k,z['correct'],z['complete'],len(z['false_retries']),len(z['missed_progress']),len(z['other'])]
    table(['Method','Correct /24','Complete /12','False retries','Missed progress','Other','Factual YES/NO /16'],
          [line(k,d[k]['exact'])+[d[k]['factual']['correct']] for k in names]+
          [line(k,z)+['—'] for k,z in r['rules'].items()])
    print('The following comparison uses only the first decision. A stalled record with a verb followed by a malformed call is a retry attempt here. Ordering compares verb-minus-text scores within a pair.\n')
    table(['Method','Correct /24','Complete /12','False retries','Missed progress','Other','Ordered /12'],
          (line(k,d[k]['first'])+[len(d[k]['ordered'])] for k in names))
    print('## Numerical fidelity\n')
    print('Numbers count disagreements with each reference. A late difference is a teacher-forced token position after the shared greedy prefix has ended. Late differences are not generated tokens. Factual top uses the entire vocabulary. Binary compares only YES against NO.\n')
    def drift(k,a):
        z=d[k][a]
        return [k,a,*[len(z[field]) for field in ('first','exact','later','fact_winners','fact_decisions')],z['faithful']]
    table(['Method','Reference','First token','Decision class','Late positions','Factual top','Binary','Faithful'],
          (drift(k,a) for a in ('merge','unmerged') for k in names if a!=k))
    print('Factual logit drift below is with respect to the ordinary merge. The largest difference spans the full logit vectors, after the output cap. The last column is the maximum absolute difference in the YES-minus-NO margin.\n')
    table(['Method','Maximum','RMS','Max binary change'],
          ([k,*[f"{d[k]['logits'][a]:.6g}" for a in ('max_abs','rmse','max_margin')]] for k in names if k!='merge'))
    def changed(k):
        z=d[k]['merge']
        return [k,*[', '.join(map(str,z[field])) or '—' for field in ('positive_changed','negative_changed','fact_winners','fact_decisions')]]
    table(['Method','Advancing','Stalled','Top IDs','Binary IDs'],(changed(k) for k in names if k!='merge'))
    print('Factual IDs above are zero based. Full logit and state hashes, changed history IDs, counts and timings are in the [scored records](observed/verdict.json).\n')
    print('## Paired histories\n')
    print('Entries give the first token T (text), V (the requested verb) or X (other), then the number of successive correct action tokens before the first mismatch and the verb-minus-text margin.\n')
    gold=judge.cases()
    tokens={k:{v['id']:v['argmax'][0] for q in hist[k]['histories'] for v in q['records']} for k in names}
    def cell(k,i):
        first=tokens[k][i]
        t='T' if first==200004 else 'V' if first==gold[i]['verb'] else 'X'
        return f"{t} {d[k]['matched_command_tokens'][i]} ({d[k]['verb_minus_text'][i]:+.3f})"
    table(['ID','Expected','Length',*names],
          ([i,'call' if s['move'] else 'text',len(s['action']),*[cell(k,i) for k in names]] for i,s in gold.items()))
    print('## Charge both directions\n')
    print('Each update spans all 120 matrices with matching fixed digests. The ordinary merge keeps 34,996,224 factor bytes and a 430-byte pooled correction. Both self-contained arrays retain the program inside the active matrix bytes. Their decoder also needs shared implementation code, shape information and a 32-byte coefficient table per selected trellis. All three trained code tables together occupy 96 bytes. The two self-contained reverse passes include launching a separate reader, preflight, writing, exporting the numerical adapter and verification.\n')
    table(['Representation','Install (s)','Return (s)','Extra recovery bytes','Changed FP16 words vs ordinary'],
        ([k,f"{z['install_s']:.3f}",f"{z['undo_s']:.3f}",f"{z['resident_recovery']:,}",f"{z.get('changes',0):,}"]
         for k,z in r['programs'].items()))
    def phase(k):
        fw=read(home/(k+'-install.json'))
        rev=read(home/(k+'-undo.json'))
        v=rev['reader']
        return [k,*[f'{t:.3f}' for t in (fw['preflight_s'],fw['commit_s'],v['preflight_s'],v['commit_s'],rev['transfer_s'])],
                f"{v['strip_bytes']:,}",f"{v['returned']:,}"]
    table(['Code','Preflight (s)','Write (s)','Reader preflight (s)','Reader write (s)','IPC data (s)','Strip bytes','Returned bytes'],
          (phase(k) for k in tests['faithful']))
    print('Paths upcast each projection for multiplication. The largest temporary FP32 projection view was 28,311,552 bytes. Every forward uses all 48 block applications and 240 targeted projection calls. The unmerged path has an extra low-rank branch on each of the 240 calls. Execution includes the full factual panel, 12 paired calls and two repeated records. Wall also charges setup and checks of the installed state. Timings are single CPU observations in a fixed order.\n')
    def cost(k):
        v=d[k]
        pairs=[a['elapsed_s'] for a in hist[k]['histories']]
        return [k,f"{hist[k]['fp32_factors']:,}",*[f'{n:.3f}' for n in
             (v['setup_s'],v['retention_s'],v['history_s'],median(pairs),max(pairs),v['execution'],v['wall_s'])]]
    table(['Path','FP32 factors','Setup (s)','Facts (s)','Histories (s)','Pair p50 (s)','Pair max (s)','Queries (s)','Wall (s)'],map(cost,names))
    a=r['initial']
    print(f"Setup took {a['setup_s']:.2f} s and reading the public adapter took {r['fetch_s']:.2f} s. The in-place projection allocation was {a['weights']:,} bytes. Total elapsed time was {r['elapsed']:.2f} s. The sum of parent and largest reader high-water memory was {r['peak']:,} bytes, counting the shared array in each process.\n")
    print(f"Unmerged positive control = {tests['positive']}. Phase alone passes fidelity = {tests['phase_only']}. Both final replay logit digests and the starting projection root matched. No public regression result opens blind evaluation.")


if __name__=='__main__':present(Path(sys.argv[1]),Path(sys.argv[2]))
