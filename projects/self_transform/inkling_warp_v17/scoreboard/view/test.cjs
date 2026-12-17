'use strict'
const { chromium }=require('playwright')
const { pathToFileURL }=require('node:url')
const path=require('node:path')
const fs=require('node:fs')
const { strict: assert }=require('node:assert')

async function check(b){
  const errors=[]
  const p=await b.newPage({viewport:{width:1270,height:960}})
  const url=pathToFileURL(path.resolve(process.argv[2])).href
  p.setDefaultTimeout(5000)
  p.on('pageerror',e=>errors.push(String(e)))
  p.on('console',m=>{if(m.type()==='error')errors.push(m.text())})
  p.on('request',r=>{if(r.url()!==url)errors.push(r.url())})
  await p.goto(url)
  assert.deepEqual(errors,[])
  const data=JSON.parse(await p.locator('#data').textContent())
  assert.equal(data.history.length,320)
  assert.equal(data.methods.length,55)
  assert.equal(await p.locator('.job').count(),20)
  assert.equal(await p.locator('.cell').count(),160)
  assert.equal(await p.locator('#left option').count(),55)
  const compare=async(x,y)=>{
    const a=await p.locator('#left').selectOption(x.id)
    const z=await p.locator('#right').selectOption(y.id)
    assert.equal(a.length,1)
    assert.equal(z.length,1)
    for(const [r,arm]of [['lscore',x],['rscore',y]]){
      assert.equal(await p.locator('#'+r+' .big').textContent(),arm.exact+' / 160')
    }
    assert.equal(await p.locator('.cell.firstwin,.cell.both').count(),x.exact)
    assert.equal(await p.locator('.cell.secondwin,.cell.both').count(),y.exact)
    assert(!/NaN|undefined|Infinity/.test(await p.locator('#charge').textContent()))
  }
  for(const [i,x]of data.methods.entries())await compare(x,data.methods[(i+1)%55])
  const left=data.methods.find(x=>x.id==='alone')
  const right=data.methods.find(x=>x.id==='plain-change8')
  await compare(left,right)
  const a=await p.locator('.cell.firstwin').count()
  const z=await p.locator('.cell.secondwin').count()
  await p.locator('#swap').click()
  assert.equal(await p.locator('.cell.firstwin').count(),z)
  assert.equal(await p.locator('.cell.secondwin').count(),a)
  await p.locator('#reset').click()
  const rows=await p.evaluate(()=>{
    return Object.fromEntries([...document.querySelectorAll('.cell')].map(btn=>{
      btn.click()
      return [btn.dataset.id,{
        text:document.querySelector('blockquote').textContent,
        title:document.querySelector('#item h3').textContent,
        lessons:[...document.querySelectorAll('#corrections li')].map(v=>v.firstChild.textContent),
        rules:[...document.querySelectorAll('#rules p')].map(v=>v.lastChild.textContent),
        labels:[...document.querySelectorAll('#item tr')].slice(1).map(r=>[...r.querySelectorAll('td')].slice(1).map(c=>c.textContent.split(' ')[0]).join(','))}]
    }))
  })
  assert.equal(Object.keys(rows).length,160)
  const labels=v=>[...v].map(k=>({'1':'Yes','0':'No','?':'Invalid'})[k]).join(',')
  for(const [i,q]of data.questions.entries()){
    const r=rows[q.id]
    assert.equal(q.text,r.text)
    assert.equal(data.jobs[q.job].title,r.title)
    assert.deepEqual(r.rules,data.rules[q.job])
    assert.deepEqual(r.lessons,data.history.filter(h=>h.job===q.job).map(h=>h.text))
    assert.deepEqual(r.labels,[q.gold,left.answers[i],right.answers[i]].map(labels))
  }
  for(const width of [1240,820,390,320]){
    await p.setViewportSize({width,height:960})
    await p.click('#reset')
    await p.evaluate(()=>{window.scrollTo(0,0)})
    if(process.argv[3]&&[1240,390].includes(width)){
      const name=path.join(process.argv[3],'page'+width+'.png')
      assert(!fs.existsSync(name))
      await p.screenshot({path:name})
    }
    await p.click('[data-mode=conflict]')
    assert.equal(await p.locator('.cell:enabled').count(),data.questions.filter(q=>q.gold[0]!==q.gold[1]).length)
    await p.click('[data-mode=flip]')
    assert.equal(await p.locator('.cell:enabled').count(),a+z)
    await p.click('#reset')
    await p.click('#next')
    await p.click('#prev')
    await p.click('#curve summary')
    await p.waitForSelector('#curve svg')
    assert.equal(await p.locator('#steps button').count(),24)
    for(const k of [0,7,15,16,23]){
      await p.locator('#steps button').nth(k).click()
      const q=[...data.history,...data.questions].slice(k*20,(k+1)*20)
      const pairs=[left,right].map(a=>q.map((x,i)=>(x.after??x.gold)===(k<16?a.teaching[k*20+i]:a.answers[(k-16)*20+i])))
      const tag=await p.locator('#stepInfo b').textContent()
      assert(tag.includes('First '+pairs[0].filter(Boolean).length+' / 20'))
      assert(tag.includes('Second '+pairs[1].filter(Boolean).length+' / 20'))
      assert.equal(await p.locator('#stepInfo li').count(),pairs[0].filter((x,k)=>x!==pairs[1][k]).length)
    }
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth),width)
    await p.click('#curve summary')
    await p.click('#lessons summary')
    await p.click('#definitions summary')
    await p.click('#resources summary')
    assert.equal(await p.locator('details[open]').count(),3)
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth),width)
    await p.click('#resources summary')
    await compare(left,left)
    await p.click('[data-mode=flip]')
    assert.equal(await p.locator('.cell:enabled').count(),0)
    assert.equal(await p.locator('#next').isEnabled(),false)
    await p.click('#reset')
    await p.locator('.cell').first().focus()
    await p.keyboard.press('ArrowRight')
    assert.equal(await p.locator('.cell').nth(1).getAttribute('aria-current'),'true')
  }
  assert.deepEqual(errors,[])
  console.log('55 methods, 160 requests, 320 feedback records and both project decisions verified across four widths. No extra requests.')
}
;(async()=>{
  const b=await chromium.launch({headless:true,args:['--disable-gpu']})
  try{await check(b)}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
