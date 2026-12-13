"""Optional offline rendering test. Never starts a server or connects to a real browser profile."""
import json,sys,tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
import display,recount as h

def render(page,source,proof,path):
    logs=[]
    page.on('pageerror',lambda e:logs.append(str(e)))
    page.on('request',lambda request:logs.append(request.url) if not request.url.startswith('file:') else None)
    page.goto(source.resolve().as_uri(),wait_until='load')
    assert page.locator('#overview button').count()==15,logs
    for gi,g in enumerate(h.GROUPS):
        for ai,a in enumerate(h.PRIMARY):
            page.locator('#overview button').nth(gi*3+ai).click()
            assert page.locator('#overview button[aria-pressed=true]').count()==1
            assert page.locator('#comparison tr').count()==(9 if a=='integer' else 8)
            assert page.locator('#caption').inner_text().casefold().startswith(display.LABELS[a].casefold())
            for rival in h.ALL:
                page.select_option('#opponent',rival)
                for off in ('0','1'):
                    page.select_option('#threshold',off)
                    expected=proof[g]['comparisons'][a]['all']['cases'][rival+('_offset' if off=='1' else '')]
                    f,l=len(expected['fixed']),len(expected['lost'])
                    n=page.locator('#pairs .row').count()
                    assert n==f+l and page.locator('#tally').inner_text().startswith(f'{f} corrected'),(g,a,rival,off)
    for how in ('fix','lost','all'):
        page.select_option('#filter',how)
        n={'fix':f,'lost':l,'all':32}[how]
        assert page.locator('#pairs .row').count()==n
    page.select_option('#filter','different')
    page.select_option('#threshold','0')
    page.locator('#overview button').first.click()
    assert not logs,logs
    for px in [1140,390,320]:
        page.set_viewport_size({'width':px,'height':850})
        page.evaluate('window.scrollTo(0,0)')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert page.evaluate('Array.from(document.querySelectorAll(".table")).every(t=>t.scrollWidth<=t.clientWidth+1)')
        if path is not None:page.screenshot(path=str(path/(str(px)+'.png')),full_page=True)
    print('Verified 15 views, 150 changes of reference or threshold, four filters and three widths offline.')

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp,sync_playwright() as p:
        root=Path(tmp)
        if '--fixture' in sys.argv:
            from test_recount import fixture
            fixture(root)
            cred=h.summary(root)['groups']
            panels=h.read(root/'duel/panels.json')
            for g,items in panels.items():
                items['rule']='Artificial data only. Synthetic test.'
                for r in items['val']:r['text']='Synthetic contrast <script>throw 3</script> only.'
            src=root/'fixture.html'
            src.write_text(display.viewer(cred,panels,Path('viewer.html.in').read_text(),'synthetic'))
        else:
            src=Path('decisions.html')
            cred=h.read(Path('recount.json'))['groups']
        browser=p.chromium.launch(channel='chrome',headless=True)
        page=browser.new_page(viewport={'width':1140,'height':850},offline=True)
        path=Path(sys.argv[sys.argv.index('--preview')+1]) if '--preview' in sys.argv else None
        render(page,src,cred,path)
        browser.close()
