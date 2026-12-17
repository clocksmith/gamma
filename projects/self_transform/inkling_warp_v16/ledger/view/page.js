'use strict';
const $ = id => document.getElementById(id)
const el = (tag, s, style) => {
  const node=document.createElement(tag)
  if(s!==undefined) node.textContent=s
  if(style) node.className=style
  return node
}
const {items,jobs,methods,history:examples,source}=JSON.parse($('raw').textContent)
const named={
  application:'Handwritten rules',plain:'Inkling · plain',cache:'All examples · staged experts',direct:'All examples · shared chat',
  corrected:'All examples + private reader',larger_examples:'Qwen 35B + examples',larger_plain:'Qwen 35B · plain',
  hindsight:'Hindsight only · rules + examples',retrieve:'Four retrieved examples',short:'First example of each answer pair',
  own:'All examples · separate job contexts',note:'Guide written by Inkling',
  selective:'Mistakes + first examples',selective_corrected:'Selective examples + reader',pooled_joint:'Shared reader across jobs',
  pooled_common:'Shared confidence correction',pooled_confidence:'Cross-job confidence'
}
const explanation={
  direct:'Inkling keeps each job’s history separately. Every job shares the original chat.',
  corrected:'Inkling also consults a small reader trained on this job’s feedback.',
  plain:'Inkling sees the two questions and the request without examples.',
  application:'A separate author wrote rules from the questions and teaching examples.',
  cache:'The same example answers were recorded with half the experts staged on the host.',
  retrieve:'The model sees four examples retrieved for each new request.',
  selective:'Inkling stores initial examples and cases it missed.',
  note:'The model wrote a guide for each job using its teaching examples.',
  own:'Each job has a separate context outside the original chat.',
  short:'Each job keeps its first example of each answer combination.',
  larger_examples:'Qwen 35B received all 16 examples per job together.',
  larger_plain:'Qwen 35B received no teaching examples.',
  hindsight:'The threshold was chosen after seeing these scores. It cannot predict fresh performance.'
}
const measure={
  'online':'Physical run covering all 480 requests. The worker also records data for other comparisons.',
  'outside-author':'Mac CPU. Preparation is separate. The author received the earlier examples in a batch.',
  'trained-projection-on-trace':'Training and replay on recorded model states. Add the parent model run.',
  'compiled-replay':'A compiled decision on recorded model states. Add the parent run.',
  'secondary-replay':'A second reading of a saved trace. Add the parent run.',
  'secondary-live':'Collected with the parent during a physical run. See its time and memory below.',
  'shared-larger':'Two Qwen methods shared one GPU worker. Only later answers were measured. Teaching, switching and recovery remain unmeasured.',
  'tried-ten':'Exploratory upper estimate using known outcomes. Incomplete timings.',
  'text-only':'CPU time is combined across text methods.',
  'known-feedback':'These runs started with all 320 earlier answers. Their collection costs extra.',
  'online-with-replay':'Postprocessing uses other jobs’ feedback. Removing one job can affect another. Add the parent run.'
}
const title=k=>named[k]||k.replaceAll('_',' ').replace('lora','LoRA ').replace('activated-','activated LoRA · ').replace('shared-','shared LoRA · ')
const tip=k=>explanation[k]||measure[methods[k].measurement]
const presets=[
  ['Learning','plain','direct'],['Bigger model','larger_examples','direct'],['Retrieval','retrieve','direct'],
  ['Rules','application','direct'],['Keep fewer','direct','selective'],['Private reader','direct','corrected'],
  ['Adapter','cache_activated-8','corrected'],['Cross-job sharing','corrected','pooled_joint']
]
const outcomes=['Neither','A only','B only','Both'],symbols=['×','A','B','✓'],styles=['neither','aonly','bonly','both']
const state={i:0},rows=new Map(),squares=new Map(),short=['No','Yes']
const itemIndex=j=>items.findIndex(x=>x.job===j)
const bits=s=>s.split('').map(x=>short[x]).join(' · ')
const correct=(side,i)=>methods[$(side).value].answers[i]===items[i].expected
const result=i=>Number(correct('a',i))+2*Number(correct('b',i))
const differs=i=>methods[$('a').value].answers[i]!==methods[$('b').value].answers[i]
function method(side){
  const k=$(side).value,m=methods[k],p=el('div',undefined,'flex')
  const count=el('strong',m.later.joint)
  count.append(el('small',' /160'))
  p.append(count,el('p','Q1 '+m.later.first+' · Q2 '+m.later.second))
  $('score-'+side).replaceChildren(p,el('p',tip(k)))
}
const units={
  worker_ms:'Full worker',setup_ms:'Setup',root_ms:'Read chat',earlier_ms:'Teaching phase',
  later_ms:'160 later answers',median_later_ms:'Later median',p95_later_ms:'Later p95',
  tracked_gpu:'Tracked GPU buffers',peak_rss:'Peak host RSS',snapshots:'Retained histories',
  portable_bytes:'Examples across jobs',created_all_paths:'Including readers',rehydrate_one_ms:'Cold restore, one job',
  warm_restore_ms:'Warm restore',restore_and_check_ms:'Restore and check',prepare_ms:'Preparation',source_bytes:'Rule files',
  load_ms:'Load',combined_tracked_gpu:'Shared GPU buffers',combined_worker_ms:'Shared full worker',combined_process_rss:'Shared peak host RSS',
  reader_total_bytes:'Readers across jobs',fit_ns:'Fit',host_replay_ns:'Host replay',adapter_bytes_per_job:'Each job',
  measurement_ms:'Trace worker',catalog_bytes:'Job catalog',host_measurement_ns:'Host replay',first_per_job_ms:'First per job',
  median_after_first_ms:'Later uses',separate_teacher_worker_ms:'Teacher worker',note_bytes:'Guides',
  replay_combined_all_readers_ms:'All reader replays',replay_combined_later_ms:'All later replays',removal_check_ms:'Removal check',
  code_later_ms:'Code only',rule_prepare_ms:'Rule prep',all_methods_first_ns:'All methods, teaching',all_methods_later_ns:'All methods, later'
}
function format(k,x){
  if(k.endsWith('_ns')) x/=1e6
  if(k.endsWith('_ms')||k.endsWith('_ns')) return x>=1000?(x/1000).toFixed(3)+' s':x.toLocaleString('en-US',{maximumFractionDigits:4})+' ms'
  return x>=1e9?(x/1e9).toFixed(3)+' GB':x>=1e6?(x/1e6).toFixed(3)+' MB':x.toLocaleString('en-US')+' B'
}
function cost(k,side=''){
  const m=methods[k],d=el('div'),dl=el('dl')
  d.append(el('h3',side+title(k)),el('p',measure[m.measurement],'detail'))
  const add=(key,value)=>dl.append(el('dt',key),el('dd',value))
  if(Number.isInteger(m.before)) add('Correct while teaching',m.before+' /320')
  if(Number.isInteger(m.all_correct)) add('Correct overall',m.all_correct+' /480')
  for(const [u,label] of Object.entries(units)){
    if(Number.isFinite(m.cost[u])) add(label,format(u,m.cost[u]))
  }
  d.append(dl,el('code','Ledger entry · '+k))
  const parent=m.cost.parent
  if(side && parent && parent in methods && parent!==k) {
    const details=el('details')
    details.append(el('summary','Parent measurement'),cost(parent))
    d.append(details)
  }
  return d
}
function show(i,jump=false){
  const req=items[i],job=jobs.find(x=>x.id===req.job),reply=side=>methods[$(side).value].answers[i]
  state.i=i
  for(const [key,s] of squares){s.classList.toggle('chosen',key===i);s.setAttribute('aria-pressed',String(key===i))}
  for(const [key,s] of rows)s.classList.toggle('chosen',key===req.job)
  $('place').textContent='Job '+req.job.slice(1)+' · '+(req.turn-15)+'/8'
  $('title').textContent=job.title
  $('item').textContent=req.text
  $('choices').replaceChildren(...job.questions.map((q,p)=>{
    const r=el('tr')
    r.append(el('td',q))
    for(const answer of [reply('a'),reply('b'),req.expected]){
      r.append(el('td',short[answer[p]],answer[p]===req.expected[p]?'':'miss'))
    }
    return r
  }))
  const ids=items.flatMap((x,t)=>x.job===req.job?[t]:[])
  const all=side=>ids.filter(t=>correct(side,t)).length
  $('summary').textContent='Complete answers on this job  ·  A '+all('a')+'/8  ·  B '+all('b')+'/8'
  $('lessons').replaceChildren(...examples.filter(x=>x.job===req.job).sort((a,b)=>a.turn-b.turn).map(x=>{
    const li=el('li',x.text)
    li.append(el('b',bits(x.after)))
    return li
  }))
  $('lessons').scrollTop=0
  if(jump && matchMedia('(max-width: 775px)').matches) $('example').scrollIntoView({block:'start'})
}
function refresh(first=true){
  const a=$('a').value,b=$('b').value
  method('a');method('b')
  const counts=[0,0,0,0]
  for(const [i,s] of squares){
    const c=result(i)
    counts[c]++
    s.className='cell '+styles[c]
    s.textContent=symbols[c]
    s.setAttribute('aria-label',s.title+' · '+outcomes[c])
  }
  const delta=counts[2]-counts[1],wins=jobs.map(job=>items.reduce((v,x,i)=>x.job===job.id?v+correct('b',i)-correct('a',i):v,0))
  $('legend').replaceChildren(...[3,1,2,0].map(c=>{
    const s=el('span')
    s.append(el('b',symbols[c],styles[c]),outcomes[c]+' '+counts[c])
    return s
  }))
  const changes=items.filter((_,i)=>differs(i)).length
  $('sub').replaceChildren(el('b',delta===0?'Same total':(delta>0?'B':'A')+' leads by '+Math.abs(delta)),
    el('span','Compared with A, B gets '+counts[2]+' more right and loses '+counts[1]+'. Across jobs B wins '+wins.filter(x=>x>0).length+', ties '+wins.filter(x=>!x).length+' and loses '+wins.filter(x=>x<0).length+'.'))
  $('next').disabled=changes===0
  $('costs').replaceChildren(cost(a,'A · '),cost(b,'B · '))
  Array.from($('presets').children).forEach((s,i)=>s.setAttribute('aria-pressed',String(a===presets[i][1]&&b===presets[i][2])))
  show(first?Math.max(0,items.findIndex((_,i)=>differs(i))):state.i)
}
function pair(a,b,first=true){$('a').value=a;$('b').value=b;refresh(first)}
function init(){
  const order=[...new Set([...presets.flatMap(p=>p.slice(1)),...Object.keys(named),...Object.keys(methods)])]
  for(const side of ['a','b']){
    for(const k of order) $(side).append(new Option(title(k),k))
    $(side).onchange=()=>refresh()
  }
  for(const [label,a,b] of presets){
    const s=el('button',label)
    s.onclick=()=>pair(a,b)
    $('presets').append(s)
  }
  for(const job of jobs){
    const s=el('button',job.title,'job')
    const ids=items.flatMap((x,i)=>x.job===job.id?[i]:[]).sort((a,b)=>items[a].turn-items[b].turn)
    s.onclick=()=>show(ids.find(differs)??itemIndex(job.id),true)
    rows.set(job.id,s);$('matrix').append(s)
    for(const i of ids){
      const cell=el('button')
      cell.title=job.title+' · request '+(items[i].turn-15)
      cell.onclick=()=>show(i,true)
      squares.set(i,cell);$('matrix').append(cell)
    }
  }
  $('reset').onclick=()=>{$('history').open=false;pair('plain','direct')}
  $('swap').onclick=()=>pair($('b').value,$('a').value,false)
  $('next').onclick=()=>{
    for(let d=1;d<=items.length;d++){
      const i=(state.i+d)%items.length
      if(differs(i)){show(i);break}
    }
  }
  $('more').onclick=()=>$('cost').scrollIntoView({block:'start'})
  $('hash').textContent=source
  pair('plain','direct')
}
init()
