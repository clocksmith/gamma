"""Offline browser check. Start a new headless context, with no network access."""
from pathlib import Path
import sys,json,random
from playwright.sync_api import sync_playwright
from build import HERE,build,packet,table,DIGEST
from pair_trace import trace


def main():
    source=HERE/'pair.html'
    assert source.read_text()==build()
    rng=random.Random(3436)
    examples=[(131072,-65536),(1,0),(-512,512),(0,0),(-1024,-512)]
    examples.extend((rng.randint(-10000000,10000000),rng.randint(-10000000,10000000)) for j in range(250))
    wanted=[trace(*q) for q in examples]
    problems=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        ctx=browser.new_context(offline=True)
        page=ctx.new_page()
        page.on('pageerror',lambda e:problems.append(str(e)))
        page.goto(source.as_uri())
        expected=json.loads(json.dumps(wanted))
        js=page.evaluate("""examples=>examples.map(v=>{
          const f=transform(v,3,false);
          return [f,transform(f[6],3,true).slice(1)];
        })""",examples)
        assert js==expected
        assert page.locator('#check').inner_text().startswith('Exact')
        for screen in [1100,390]:
            page.set_viewport_size(dict(width=screen,height=780))
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert page.locator('h1').count()==1
            if len(sys.argv)>1:
                pos=0
                for i in range(4):
                    page.evaluate('y=>scrollTo(0,y)',pos)
                    page.screenshot(path=str(Path(sys.argv[1])/('pair-%d-%d.png'%(screen,i))))
                    if page.evaluate('scrollY+innerHeight>=document.documentElement.scrollHeight'):break
                    pos+=752
                page.evaluate('scrollTo(0,0)')
        for m in range(4):
            page.locator('button[data-type="%d"]'%m).click()
            page.locator('#undo').click()
            for i in range(12):
                assert page.locator('#check').inner_text().startswith('Exact')
                page.locator('#prev').click()
            assert page.locator('#step').inner_text()=='Step 0 of 12'
            for i in range(12):page.locator('#next').click()
            assert 'Back at' in page.locator('#explain').inner_text()
        page.locator('#x0').fill('-16777215')
        assert page.locator('#check').inner_text().startswith('Rejected')
        assert page.locator('#next').is_disabled()
        page.locator('#x0').fill('2.5')
        assert page.locator('#check').inner_text().startswith('Choose')
        page.locator('#reset').click()
        assert not problems,problems
        browser.close()
    print(json.dumps(dict(pairs=len(examples),settings=4,views=2,rejected=2,exact=True,program=DIGEST),sort_keys=True))

if __name__=='__main__':main()
