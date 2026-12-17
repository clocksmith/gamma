"""Build the same public ledger for the three observation streams after audit."""
import json
import sys
from pathlib import Path
from zipfile import ZipFile

BASE = Path(__file__).resolve().parent


def show(header, rows):
    def line(cols):
        return '| ' + ' | '.join(map(str, cols)) + ' |'
    print(line(header))
    print(line(['---'] + ['---:'] * (len(header)-1)))
    for row in rows:
        assert len(row) == len(header)
        print(line(row))
    print()


def tables(mode):
    if mode not in ('plain','cache','retrieve'):
        raise ValueError(mode)
    with ZipFile(BASE/'receipts/queues'/f'{mode}.zip') as z:
        stream = json.loads(z.read('stream/metrics.json'))
        decision = json.loads(z.read('replay/grade.json'))
    assert stream['mode'] == mode
    code = json.loads((BASE/'receipts/ordinary/grade.json').read_bytes())['arms']['rule']
    catalog = json.loads((BASE/'jobs.json').read_bytes())
    print(f'# Decisions by job, {mode} stream\n')
    print('Both answers must be right. The first column of scores is a subset of rounds 1-4. '
          'All changes are relative to the unchanged answer for the same input. '
          'Feedback ends after round 16.\n')
    t = stream['phases']
    rows = []
    for k in ('base','calibrate','small','medium','output','large'):
        if k not in t:
            continue
        v = t[k]
        y = v['final']
        rows.append([k]+[v[x]['joint'] for x in ('first','initial','middle','late','final')] +
                    [y[x] for x in ('first','second','gains','losses')])
    show(['Readout','1 /20','1-4 /80','5-10 /120','11-16 /120','17-24 /160','Q1 /160','Q2 /160','Gained','Lost'],rows)
    print('## Last eight requests in each job\n')
    print('The second column counts wrong original pairs among the first 16. The next column charges all 16 answers and updates. '
          'Code was written separately with all 16 examples. Last two columns refer to replay.\n')
    rows = []
    for job in catalog:
        j = job['id']
        a = stream['jobs'][j]
        rows.append([j+' '+job['title'],a['labels_changed'],format(a['fit_all_ms']/1000,'.3f'),code['jobs'][j]['joint']]+
                    [a['quality'][k[0]]['joint'] for k in live_order(t)]+
                    [decision['outcomes'][k]['jobs'][j]['joint'] for k in ('teacher','rev4fit')])
    show(['Job','Corrections /16','Time (s)','Code']+[k for k,_ in live_order(t)]+['Teacher','Fitted 4-bit'],rows)
    print('## Output-row replay\n')
    print('The teacher fits the 16 decisions per field. All comparisons below are against that teacher. '
          'Agreement counts requests with both decisions identical, including any mistakes. '
          'File size is for both fields in one job. Host times include program loading and verification.\n')
    rows = []
    for name in ('base','unrounded','teacher','rev4nearest','rev4fit','lora4nearest','lora4fit','rev8nearest','rev8fit','lora8nearest','lora8fit'):
        a=decision['outcomes'][name]
        med=a.get('host_wall_ns',{}).get('median')
        rows.append([name]+[a[k] for k in ('joint','first','second','teacher_agreement','gains','losses')]+
                    [a['bytes']//20 if 'bytes' in a else '-',format(med/1e6,'.3f') if med else '-'])
    show(['Program','Both /160','Q1','Q2','Agreement','Gained','Lost','Bytes/job','Median ms'],rows)
    print('## Shared worker\n')
    print('Observed cost for a complete stream on one peer. Answer timing includes shared recording and checks. '
          'Readout variations computed later on CPU do not contribute to the worker times.\n')
    a=stream['stream']
    b=stream['time']['final']
    show(['Phase','Median ms','p95 ms','Total s'],[[label,format(d['median'],'.2f'),format(d['p95'],'.2f'),format(d['total']/1000,'.3f')] for label,d in [
         ('Feedback requests + update',stream['time']['feedback']['total_ms']),('Scored requests',b['total_ms']),
         ('Of which, restore',b['restore_ms']),('Of which, record states',b['states_ms'])]])
    print(f"The worker took {a['elapsed']/1000:.3f} s including setup and checks. "
          f"Peak tracked device allocation reached {a['peak_device']:,} bytes. "
          f"Peak recorded snapshot storage reached {a['max_snapshot_bytes']:,} bytes. "
          f"The model supplied {a['observation_bytes']:,} bytes of states for the local replay.")


def live_order(t):
    return [(k,t[k]) for k in ('base','calibrate','small','medium','output','large') if k in t]


if __name__=='__main__':
    tables(sys.argv[1])
