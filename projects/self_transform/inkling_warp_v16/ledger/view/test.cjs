'use strict'
const {chromium}=require('playwright')
const {pathToFileURL}=require('node:url')
const path=require('node:path')
const {strict:assert}=require('node:assert')
;(async()=>{
  const browser=await chromium.launch({headless:true,args:['--disable-gpu']})
  const file=pathToFileURL(path.resolve(process.argv[2]||path.join(__dirname,'index.html'))).href
  const errors=[]
  try{
    const tab=await browser.newPage()
    tab.on('request',r=>{if(r.url()!==file) errors.push('Request '+r.url().slice(0,60))})
    tab.on('pageerror',err=>errors.push(String(err)))
    tab.on('console',m=>{if(m.type()==='error')errors.push(m.text())})
    await tab.goto(file)
    assert.deepEqual(errors,[])
    assert.equal(await tab.locator('.cell').count(),160)
    assert.equal(await tab.locator('#a option').count(),84)
    assert.equal(await tab.locator('#b option').count(),84)
    assert.equal(await tab.locator('.cell.bonly').count(),40)
    assert.equal(await tab.locator('.cell.aonly').count(),13)
    await tab.click('#swap')
    assert.equal(await tab.locator('.cell.aonly').count(),40)
    await tab.click('#reset')
    for(const width of [1240,820,390,320]){
      await tab.setViewportSize({width,height:925})
      await tab.evaluate(()=>document.querySelector('#reset').click())
      await tab.evaluate(()=>scrollTo(0,0))
      if(process.argv[3]) await tab.screenshot({path:path.join(process.argv[3],width+'.png')})
      const result=await tab.evaluate(full=>{
        const $=id=>document.getElementById(id)
        const raw=JSON.parse($('raw').textContent)
        const check=k=>{if(document.documentElement.scrollWidth>innerWidth) throw Error(k+' overflow '+document.documentElement.scrollWidth)}
        for(const s of document.querySelectorAll('#presets button')){
          s.click()
          if(s.getAttribute('aria-pressed')!=='true')throw Error('preset')
          check(s.textContent)
        }
        const options=[...$('b').options]
        for(const [i,option] of options.entries()){
          $('a').value=options[(i+13)%options.length].value
          $('b').value=option.value
          $('b').dispatchEvent(new Event('change'))
          const a=raw.methods[$('a').value],b=raw.methods[$('b').value]
          if(!a||!b) throw Error(option.value)
          if(full){
            const total={aonly:0,bonly:0,both:0,neither:0}
            raw.items.forEach((x,j)=>{
              const aa=a.answers[j]===x.expected,bb=b.answers[j]===x.expected
              total[aa?bb?'both':'aonly':bb?'bonly':'neither']++
            })
            for(const [key,n] of Object.entries(total)){
              if(document.querySelectorAll('.cell.'+key).length!==n) throw Error(key)
            }
          }
          check(option.value)
        }
        $('reset').click()
        for(const j of document.querySelectorAll('.job')){
          j.click()
          if(j.textContent!==$('title').textContent||$('lessons').children.length!==16)throw Error(j.textContent)
        }
        $('history').open=true
        const seen=new Set()
        for(const s of document.querySelectorAll('.cell')){
          s.click()
          const j=raw.jobs.find(x=>x.title===$('title').textContent)
          const turn=15+Number($('place').textContent.split(' · ')[1].split('/')[0])
          const index=raw.items.findIndex(x=>x.job===j.id && x.turn===turn)
          const item=raw.items[index]
          if(!item||item.text!==$('item').textContent||!s.classList.contains('chosen'))throw Error('row')
          const readings=[raw.methods.plain.answers[index],raw.methods.direct.answers[index],item.expected]
          Array.from($('choices').rows).forEach((row,p)=>readings.forEach((y,q)=>{
            if(row.cells[q+1].textContent!==(y[p]==='0'?'No':'Yes')) throw Error('label')
          }))
          if(full||turn===16)check(item.id)
          seen.add(index)
        }
        $('history').open=false
        $('reset').click()
        const distinct=new Set()
        while(!distinct.has($('place').textContent)){
          distinct.add($('place').textContent);$('next').click()
          if(distinct.size>160)throw Error('did not wrap')
        }
        if(distinct.size!==raw.items.filter((x,i)=>raw.methods.plain.answers[i]!==raw.methods.direct.answers[i]).length)throw Error('skipped difference')
        $('b').value='plain';$('b').dispatchEvent(new Event('change'))
        if(!$('next').disabled)throw Error('identity')
        return {seen:seen.size,options:options.length,differences:distinct.size}
      },width===1240)
      assert.equal(result.seen,160)
      console.log(width,result)
    }
    assert.deepEqual(errors,[])
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
