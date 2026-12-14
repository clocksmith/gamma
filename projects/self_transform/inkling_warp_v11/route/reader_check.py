"""Optional offline interactive test only. Uses either synthetic counts or checked receipts."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json,sys,tempfile,random
import reader

def fixture():
    rng=random.Random(29108)
    p=reader.tables.read('../bithead/panel.json')
    ver=reader.tables.read('../bithead/roster.json')
    idx=[i for i,_,_ in p['assess']]
    def record(arm):
        pr=rng.uniform(.35,.92)
        return dict(arm=arm,indices=idx,predicted=[label if rng.random()<pr else (label+1)%64 for _,label,_ in p['assess']])
    first=[record(k) for k in ver['arms']]
    other=[record(k) for k in ('FQ01','FQ_raw','E8')]
    tab=reader.evaluate(p,ver,first,other)
    pred={v['arm']:v['predicted'] for v in first+other}
    totals={k:dict(correct=v['correct'],byte_count=rng.randrange(850,28000),read_ns=20000000,extra=0,changed=0)
            for k,v in tab['arms'].items()}
    return dict(classes=['Synthetic <code> '+str(i) for i in range(64)],requests=[v[:2] for v in p['assess']],
                pred=pred,summary=totals,comparison=tab['comparisons'],gates=tab['quality_gate'],controls=ver['controls'])

def main():
    fake='--fixture' in sys.argv
    report=fixture() if fake else reader.report()
    with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
        src=Path(tmp,'check.html') if fake else Path('readout.html')
        if fake:src.write_text(reader.build(report).replace("Development results", "SYNTHETIC CHECK ONLY").replace("Does changing the weights beat a LoRA?", "Artificial test values only"))
        logs=[]
        b=pw.chromium.launch(channel='chrome',headless=True)
        p=b.new_page(viewport={'width':1200,'height':840},offline=True)
        p.set_default_timeout(3500)
        p.on('pageerror',lambda err:logs.append(str(err)))
        p.on('request',lambda r:logs.append(r.url) if not r.url.startswith('file:') else None)
        p.goto(src.resolve().as_uri())
        assert p.locator('#scores tr').count()==27,logs
        if '--preview' in sys.argv:p.screenshot(path=sys.argv[sys.argv.index('--preview')+1]+'.png')
        for primary in ('BF01','FQ01'):
            p.locator('#'+primary).click()
            for op,r in report['comparison'][primary].items():
                p.select_option('#opponent',op)
                assert f"{r['corrected']} gained · {r['broken']} lost" in p.locator('#nums').inner_text()
                diff=[int(v.replace('−','-')) for v in p.locator('#classes button').all_text_contents()]
                assert len(diff)==64 and sum(diff)==r['corrected']-r['broken']
                assert sum(d>0 for d in diff)==r['classes_won']
            for j in [0,9,20,63]:
                p.locator('#classes button').nth(j).click()
                assert p.locator('#rows tr').count()==16 and p.locator('#classes [aria-pressed=true]').count()==1
                assert report['classes'][j].replace('_',' ') in p.locator('#inspect').inner_text()
        p.select_option('#sort','read_ns')
        p.select_option('#scope','primary')
        assert p.locator('#scores tr').count()==10
        p.select_option('#scope','matched')
        assert p.locator('#scores tr').count()==sum(x['byte_count']<=18496 for x in report['summary'].values())
        p.select_option('#scope','all')
        p.select_option('#sort','byte_count')
        p.locator('#scores button[data-key=byte8]').click()
        assert p.locator('#opponent').input_value()=='byte8'
        p.set_viewport_size({'width':375,'height':820})
        assert p.evaluate('document.documentElement.scrollWidth')<=375
        assert not logs,logs
        if '--preview' in sys.argv:p.screenshot(path=sys.argv[sys.argv.index('--preview')+1]+'-phone.png')
        b.close()
        print('Viewer verified over 52 comparisons, 64 classes, 3 filters, 2 viewport sizes. Synthetic inputs' if fake else 'Viewer verified against 52 scored comparisons on 64 classes, 3 filters and 2 viewport sizes.')

if __name__=='__main__':main()
