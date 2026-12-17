'use strict'
const by = id => document.getElementById(id)
const el = (tag, text, cn) => {
  const node = document.createElement(tag)
  if (text !== undefined) node.textContent = text
  if (cn) node.className = cn
  return node
}
const {jobs, history: past, questions, methods, rules, sha} = JSON.parse(by('data').textContent)
const lookup = Object.fromEntries(methods.map(m => [m.id, m]))
const dif = q => q.gold[0] !== q.gold[1]
const conflict = questions.filter(dif).length
const choice = x => ({'1': 'Yes', '0': 'No', '?': 'Invalid'})[x]
const m = ['both','firstwin','secondwin','neither']
const tags = ['✓','1','2','×']
const names = ['Both right','First only','Second only','Both miss']
const fmt = x => x.toLocaleString('en-US')
const cells = []
let mode = 'all', selected = -1, live = [], pair = []

function init(){
  by('dif').textContent = conflict + ' of 160'
  by('sha').textContent = 'Scores · SHA-256  ' + sha
  for (const select of [by('left'),by('right')]) {
    let group
    for (const [i,method] of methods.entries()) {
      const labels = {0:'Inkling 2 Mini',5:'Ordinary program',6:'Larger peer',11:'Program fallback',16:'After one neutral read',26:'After separate histories',35:'After one set decision',45:'After retrieval'}
      if (labels[i]) {
        group = el('optgroup')
        group.label = labels[i]
        select.append(group)
      }
      group.append(new Option(method.title,method.id))
    }
    select.addEventListener('change',refresh)
  }
  for(const [i,cn] of m.entries()){
    const part=el('span')
    part.append(el('b',tags[i],'tick '+cn),' '+names[i])
    by('key').append(part)
  }
  for(const [key,job] of Object.entries(jobs)){
    const row = el('div',undefined,'job')
    row.setAttribute('role','group')
    row.setAttribute('aria-label',job.title)
    const name = el('span',job.title,'jobName')
    row.append(name)
    let rank=0
    for (const [i,q] of questions.entries()) {
      if (q.job!==key) continue
      const btn=el('button')
      btn.type='button'
      btn.dataset.id=q.id
      btn.dataset.n=String(++rank)
      btn.addEventListener('click',()=>{
        openRequest(i)
        if (matchMedia('(max-width:810px)').matches) by('detail').scrollIntoView({block:'start'})
      })
      btn.addEventListener('keydown',e=>{
        const step = {ArrowRight:1,ArrowLeft:-1,ArrowUp:-8,ArrowDown:8}[e.key]
        if(!step) return
        e.preventDefault()
        const space=[...by('grid').querySelectorAll('button')]
        for (let a=space.indexOf(btn)+step;a>=0&&a<space.length;a+=step){
          if(space[a].disabled) continue
          space[a].focus()
          openRequest(cells.indexOf(space[a]))
          break
        }
      })
      cells[i]=btn
      row.append(btn)
    }
    by('grid').append(row)
  }
  for(const button of document.querySelectorAll('[data-mode]')){
    button.onclick=()=>{mode=button.dataset.mode;refresh()}
  }
  by('prev').onclick=()=>step(-1)
  by('next').onclick=()=>step(1)
  by('swap').onclick=()=>{
    const v=by('left').value
    by('left').value=by('right').value
    by('right').value=v
    refresh()
  }
  by('reset').onclick=reset
  reset()
}

function reset(){
  mode='all'
  round=16
  selected=-1
  by('left').value='alone'
  by('right').value='plain-change8'
  refresh()
}
function outcome(i){
  return (pair[0].answers[i]===questions[i].gold?0:2)+(pair[1].answers[i]===questions[i].gold?0:1)
}
function score(node,method){
  const correct = questions.filter((q,i)=>q.gold===method.answers[i])
  const both=correct.filter(dif).length
  const numbers=[
    [correct.length+' / 160','Both right'],
    [both+' / '+conflict,'Disagree'],
    [(correct.length-both)+' / '+(160-conflict),'Agree'],
    [method.earlier===null?'—':method.earlier+' / 320','Learning']
  ]
  node.replaceChildren(...numbers.map(([n,title],i)=>{
    const item=el('span')
    item.append(el('strong',n,i?'count':'big'),el('span',title,'label'))
    return item
  }))
}

function refresh(){
  pair=[lookup[by('left').value],lookup[by('right').value]]
  score(by('lscore'),pair[0])
  score(by('rscore'),pair[1])
  const counts = [0,0,0,0]
  live=[]
  for(const button of document.querySelectorAll('[data-mode]'))button.setAttribute('aria-pressed',String(button.dataset.mode===mode))
  for(const [i,q] of questions.entries()){
    const o=outcome(i)
    const on=mode==='all'||(mode==='flip'&&(o===1||o===2))||(mode==='miss'&&o===3)||(mode==='conflict'&&dif(q))
    const btn=cells[i]
    btn.className='cell '+m[o]
    btn.textContent=on?tags[o]:''
    btn.disabled=!on
    const info=jobs[q.job].title+' · request '+btn.dataset.n+' · '+(on?names[o]:'Outside filter')
    btn.title=info
    btn.setAttribute('aria-label',info)
    if(on){counts[o]++;live.push(i)}
  }
  by('summary').replaceChildren(el('strong',live.length+' shown'),...counts.map((v,i)=> {
    const a=el('span')
    a.append(el('b',v),names[i].toLowerCase())
    return a
  }))
  openRequest(live.includes(selected)?selected:live.find(i=>dif(questions[i])&&[1,2].includes(outcome(i)))??live[0]??-1)
  by('charge').replaceChildren(...pair.map(charge))
  if(by('curve').open)drawRounds()
}
function step(s){
  if(live.length<2)return
  openRequest(live[(live.indexOf(selected)+s+live.length)%live.length])
}

function openRequest(i){
  if(selected!==i){
    by('lessons').open=false
    by('definitions').open=false
  }
  selected=i
  for(const [pos,c] of cells.entries())c.setAttribute('aria-current',String(pos===i))
  by('prev').disabled=by('next').disabled=live.length<2
  by('definitions').hidden=by('lessons').hidden=i===-1
  const target=by('item')
  target.replaceChildren()
  if(i===-1){
    by('location').textContent='Nothing selected'
    target.append(el('p','No requests match this combination. Choose another filter or method.'))
    return
  }
  const q=questions[i],job=jobs[q.job]
  by('location').textContent=(live.indexOf(i)+1)+' / '+live.length+'  ·  '+q.id+'  ·  '+(dif(q)?'Disagree':'Agree')
  target.append(el('h3',job.title),el('p',job.question),el('blockquote',q.text))
  const table=el('table')
  const titles=el('tr')
  titles.append(el('th','Decision'),el('th','Project A'),el('th','Project B'))
  table.append(titles)
  for(const [name,ans,owner] of [['Owner',q.gold,true],...pair.map((v,k)=>[(k+1)+' · '+v.title,v.answers[i],false])]){
    const tr=el('tr')
    tr.append(el('td',name))
    for(let j=0;j<2;j++){
      const same=ans[j]===q.gold[j]
      tr.append(el('td',choice(ans[j])+(owner?'':same?' ✓':' ×'),owner?'':(same?'right':'wrong')))
    }
    table.append(tr)
  }
  target.append(table)
  by('rules').replaceChildren(...rules[q.job].map((s,index)=>{
    const p=el('p')
    p.append(el('strong','Project '+(index?'B':'A')+' · '),s)
    return p
  }))
  by('corrections').replaceChildren(...past.filter(e=>e.job===q.job).map(e=>{
    const row=el('li',e.text)
    row.append(el('span','A  '+choice(e.after[0])+'     ·     B  '+choice(e.after[1])))
    return row
  }))
}
function charge(method,i){
  const cost=method.cost, area=el('section')
  const dl=el('dl')
  const row=(name,value)=>{
    const line=el('div')
    line.append(el('dt',name),el('dd',value))
    dl.append(line)
  }
  const bytes=n=>fmt(n)+' B'
  const time=x=>x.toFixed(2)+' s'
  area.append(el('h3',(i+1)+' · '+method.title),dl)
  if(cost.type==='ink'){
    row('Source history',cost.raw)
    row('Worker, all stages',time(cost.total))
    row('160 later requests',time(cost.late))
    row('Median later request',time(cost.median/1000))
    row('95th percentile per restore',cost.restore.p95.toFixed(1)+' ms')
    row('History restores',fmt(cost.restore.n))
    row('Confirmation time, slowest job',time(cost.update/1000))
    for(const [id,saved,ms,tokens,check]of cost.removals){
      row(id+' · keep '+(saved===0?'A':'B'),time(ms/1000)+' + '+time(check/1000)+' check')
      row('Tokens read again',fmt(tokens))
    }
    row('Buffers after feedback',bytes(cost.buffer))
    row('Approved examples',bytes(cost.approvals))
    if(cost.reader){
      const r=cost.reader
      row('Largest extra file',bytes(r.largest))
      row('All extra files',bytes(r.files))
      row('Retained training state',bytes(r.retained_teaching_bytes))
      row('CPU updates and advice',time(r.extra_train_ms/1000))
      row('CPU later use',time(r.extra_use_ms/1000))
      row('CPU verification',time(r.extra_check_ms/1000))
      row('With extra fitting, slowest job',time(r.update_peak_ms/1000))
      row('Single project isolation',r.isolated?'Yes':'No')
      row('Host checks with one file',fmt(r.role_checks))
    }
    area.append(el('p','The history test removes one project on two requests when the source has saved examples. A separate host check uses the recorded states. The worker includes recording time.'))
  }else if(cost.type==='larger'){
    row('160 requests on the peer',time(cost.total))
    area.append(el('p','The larger reference ran six interleaved prompts per request. Its clock excludes feedback, shared startup and a complete recovery check.'))
  }
  if(cost.peak)row('Peak device allocation',bytes(cost.peak))
  if(cost.type==='code'||cost.also){
    const c=cost.also||cost
    row('Code preparation',time(c.prep))
    row('Source size',bytes(c.bytes))
    row('160 local evaluations',c.use.toFixed(2)+' ms')
    area.append(el('p','The programmer used all earlier decisions. Costs for the remote coding model are unavailable.'))
  }
  return area
}
let round=16
const ink=['#00655f','#a3501c']
const series=[...past,...questions]
const answer=(method,idx)=>idx<320?method.teaching?.[idx]:method.answers[idx-320]
const keyOf=q=>q.after??q.gold
const roundLabel=k=>k>=16?'Later request '+(k-15):'Feedback round '+(k+1)
function vector(tag,attrs,text){
  const n=document.createElementNS('http://www.w3.org/2000/svg',tag)
  for(const [key,val]of Object.entries(attrs))n.setAttribute(key,String(val))
  if(text)n.textContent=text
  return n
}
function drawRounds(){
  const host=by('lines'),picks=by('steps')
  const swatches=el('div',undefined,'swatches')
  const w=Math.max(310,host.clientWidth),left=30,top=18,height=144,dx=(w-left-4)/24
  const graph=vector('svg',{viewBox:'0 0 '+w+' 205',role:'img','aria-label':'Correct pairs by round, out of 20'})
  const px=i=>left+(i+.5)*dx,py=v=>top+height*(20-v)/20
  graph.append(vector('rect',{x:left+16*dx,y:top-4,width:8*dx,height:height+4,fill:'#fff6ea'}))
  for(const y of [0,5,10,15,20]){
    graph.append(vector('line',{x1:left,y1:py(y),x2:w-4,y2:py(y),stroke:'#d8dfdc'}),
      vector('text',{x:0,y:py(y)+4,'font-size':12,fill:'#435955'},String(y)))
  }
  graph.append(vector('line',{x1:left+16*dx,x2:left+16*dx,y1:top-5,y2:py(0),stroke:'#715138','stroke-dasharray':'3 3'}),
    vector('text',{x:left,y:187,fill:'#526864','font-size':12},'Feedback 1–16'),
    vector('text',{x:w-5,y:187,fill:'#703807','font-size':12,'text-anchor':'end'},'Later 1–8'))
  const bar=vector('rect',{x:left+round*dx,y:top-4,width:dx,height:height+4,fill:'#143535','fill-opacity':.09})
  graph.append(bar)
  const batches=[]
  for(const [j,method]of pair.entries()){
    const name=el('b',(j+1)+' · '+method.title+(method.teaching?'':' (later only)'))
    name.style.color=ink[j]
    swatches.append(name)
    const points=[]
    const values=[]
    for(let k=0;k<24;k++){
      const batch=series.slice(k*20,k*20+20)
      if(!method.teaching&&k<16){values.push(null);continue}
      const score=batch.filter((q,i)=>answer(method,k*20+i)===keyOf(q)).length
      values.push(score)
      points.push([px(k),py(score)])
    }
    batches.push(values)
    graph.append(vector('polyline',{points:points.map(p=>p.join(',')).join(' '),stroke:ink[j],fill:'none',
      'stroke-width':2.2,'stroke-dasharray':j===1?'6 3':'none'}))
    for(const [x,y] of points)graph.append(vector('circle',{cx:x,cy:y,r:j===0?3.9:2.5,fill:ink[j]}))
  }
  host.replaceChildren(swatches,graph)
  const buttons=[]
  function pick(k){
    round=k
    bar.setAttribute('x',String(left+k*dx))
    for(const [i,b]of buttons.entries())b.setAttribute('aria-pressed',String(i===round))
    const details=by('stepInfo')
    details.replaceChildren(el('b',roundLabel(k)+' · '+batches.map((v,i)=>['First','Second'][i]+' '+(v[k]===null?'unavailable':v[k]+' / 20')).join('  ·  ')))
    if(batches.some(v=>v[k]===null)){
      details.append(el('p','At least one method was only tested after feedback ended.'))
      return
    }
    const cases=el('ul')
    for(let i=20*k;i<20*(k+1);i++){
      const q=series[i],key=keyOf(q)
      const sides=pair.map(v=>answer(v,i))
      if((sides[0]===key)===(sides[1]===key))continue
      const item=el('li')
      const proj=sides[0]===key?'First':'Second'
      const words=s=>[...s].map(choice).join(' / ')
      item.append(el('strong',jobs[q.job].title+' · '+proj+' only'),el('p',q.text),
         el('small','Project A / B · Owner '+words(key)+' · First '+words(sides[0])+' · Second '+words(sides[1])))
      cases.append(item)
    }
    if(cases.children.length)details.append(cases)
    else details.append(el('p','The methods got the same set of requests right in this round.'))
  }
  for(let k=0;k<24;k++){
    const btn=el('button',k+1,k>=16?'later':'early')
    btn.setAttribute('aria-label',roundLabel(k))
    btn.onclick=()=>pick(k)
    buttons.push(btn)
  }
  picks.replaceChildren(...buttons)
  pick(round)
}
by('curve').addEventListener('toggle',()=>{if(by('curve').open)drawRounds()})
window.addEventListener('resize',()=>{if(by('curve').open)drawRounds()})
init()
