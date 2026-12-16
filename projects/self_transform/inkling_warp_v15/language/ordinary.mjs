// Ordered token rules. First letter of a value token identifies its field.
const terms = {
  I1:'changeid',
  I0:'(?:id|identifier|ticket number|change number) (?:is |was )?(?:missing|unknown|unavailable|omitted|tbd|forgotten|not (?:set|provided|given|assigned|known|included))',
  Ba:'blocked|blockers?|blocks? (?:on|in place|active)|on hold|held up|under a hold|hard block|cannot proceed|stop ship',
  B:'unblocked|unblocking|blocker free|free of blockers|(?:block|hold|blocker) (?:has been |was |is )?(?:lifted|removed|cleared|resolved|gone|off)',
  Kd:'(?:(?:api|source|package|code|developer|user|release) )?(?:docs?|documentation|read ?me|change ?log|handbook|tutorials?|manual|guides?|markdown|prose|help (?:text|pages?)|release notes?|typos?|spelling|comments?|copy edits?|md|wording)|text only',
  Kp:'dep(?:s|endency|endencies)?|packag(?:e|es|ing)|librar(?:y|ies)|lock ?files?|version (?:bumps?|pins?)|bump(?:s|ed|ing)?|(?:re)?pinn?(?:ing|ed)?|third party (?:lib|module)|vendored|manifest|requirements txt|module (?:update|upgrade)',
  Ka:'apis?|end ?points?|interfaces?|signatures?|(?:(?:public|external|client facing|wire|request|response|exposed|http|rest|rpc) )+(?:surface|contracts?|routes?|methods?|fields?|schemas?|shapes?|format|protocol)|public facing contract|rest|rpc',
  Ks:'source(?:s| code)?|src|code(?:base)?|app(?:lication)? (?:patch|change|logic)|logic|refactor(?:ing|ed|s)?|implementation|internals?|runtime|algorithm|bug ?fix|code path|function bodies|business logic|executable',
  AU:'audits?|audited|security (?:checks?|scan|screen)|compliance check',
  RV:'reviews?|reviewers?|approvers?|peer review|maintainers?|pr review',
  TS:'tests?|checks?|build|ci|specs?|suite|pipeline',
  Rc:'approved|approves?|signed (?:it |this )?off|gave (?:us |it |me )?(?:the )?(?:ok|go ahead|nod)|accepted|lgtm|thumbs? up|green lit|greenlit|blessed|rubber stamped|plus one',
  Rf:'declined|denied|rejected|refused|vetoed|veto|nixed|thumbs? down|turned (?:it |this )?down|shot (?:it )?down|said no|would not sign off|withheld|changes requested|requested changes',
  RA:'approvals?|sign ?off|green light|blessing|go ahead',
  Ac:'all clear|clear(?:ed)?|passes|pass(?:ed|ing)?|clean|green|ok(?:ay)?|good|successful(?:ly)?|succeeded|fine|in the clear|looks? good|came through|positive|favorable|squeaky clean|(?:without|no|zero) (?:issues?|findings?|problems?|flags?|concerns?)',
  Af:'fail(?:s|ed|ure|ing)?|red|flunked|unsuccessful|negative|bad|did not pass|did not clear|did not go through|has failed|bombed|found (?:a |some )?(?:issues?|problems?)',
  Ap:'pending|in progress|in flight|under ?way|ongoing|outstanding|incomplete|in limbo|(?:still )?(?:open|running|waiting|in process|not (?:yet )?(?:done|finished|complete|completed|back|in)|yet to (?:finish|complete)|processing)|still out|yet to come back|queued|not finished yet|waiting on|awaiting|has not (?:yet )?(?:finished|completed|come back|returned|cleared)',
  A:'missing|unknown|unreported|unspecified|unavailable|omitted|unclear|unsure|forgot(?:ten)?|absent|not (?:given|provided|listed|specified|reported|included|known|available|sure|stated|mentioned|supplied)|tbd|no (?:word|idea|info|information|details|status|result)|cannot (?:find|remember|tell)',
  U1:'urgent|urgency|asap|emergenc(?:y|ies)|hot ?fix|time (?:critical|sensitive)|(?:high|top|highest) priority|rush(?:ed)?|expedit(?:e|ed)|right away|immediately|critical|in a hurry|cannot wait|p0|priority one|fast track|hurry',
  U:'routine|(?:low|normal|ordinary|standard) priority|non ?urgent|can wait|take your time',
  F1:'flak(?:e?s?|e?y|iness|ing)|intermittent(?:ly)?|erratic|unreliable|unstable|instability|sporadic(?:ally)?|non ?deterministic|inconsistent|temperamental|unpredictable|on and off|(?:sometimes|occasionally|randomly) fail(?:s|ing)?|fail(?:s|ing)? (?:sometimes|occasionally|randomly)|flicker(?:ing)?|spotty|fail(?:s|ing)? every so often',
  F:'stable|reliable|consistent|deterministic|solid|settled down|rock solid|steady',
  P1:'priva(?:te|cy)|confidential|sensitive|personal (?:data|info|details)|restricted|proprietary|pii|customer data|secret(?:s)?|non ?public|internal (?:data|fixtures?|dataset)',
  P:'public (?:data|fixtures?|dataset|inputs?|information|test data)|anonymized|non ?sensitive|public',
  O1:'off ?line|air ?gapped|air gap|disconnected|unplugged|isolated|without (?:a |any )?(?:network|internet|connection)|no (?:access to )?(?:the )?(?:network|internet|connectivity|connection|wifi|net|egress)|(?:network|internet|connection|wifi|net) (?:is )?(?:out|down|unavailable|disabled|off|gone)|cannot (?:get online|connect|reach the network)',
  O:'on ?line|connected|connectivity|network access|internet access|(?:network|internet) (?:is )?(?:back|up|available|working)',
  C:'(?:cold|stale|empty|broken|invalid|unavailable) cache|cache (?:is |was )?(?:a )?(?:miss(?:ed)?|cold|unusable|empty|busted|unavailable|stale|disabled|missing|invalid|down|off|not (?:warm|ready|available))',
  C1:'cach(?:e|ed|ing|es)|cache hit|warm build|warm',
  Dl:'(?:default|usual|normal|standard) runner|(?:either|any|whatever) (?:runner|machine|host)|no (?:runner|host|placement) preference',
  Ds:'(?:default|usual|normal|standard) (?:tests?|suite|coverage)|(?:either|any) suite|no (?:test |suite |coverage )preference',
  Lc:'cloud(?:y)?|remote(?:ly)?|off ?site|managed (?:pool|runner|machine)|hosted|shared (?:pool|runner)|external runner|server farm',
  Ll:'local(?:ly)?|on prem(?:ises?)?|on ?site|(?:my|our|this|the|developer s?|dev|project) (?:own |dev |development |local )?(?:machine|box|laptop|desktop|workstation|computer|pc)|laptop|workstation|in house|on device',
  Sf:'full(?:est)?|whole (?:suite|thing|lot|test|set|battery)|all (?:the )?(?:tests?|checks?|suites?)|everything|broad(?:er)?|comprehensive|exhaustive|integration|end to end|regression|(?:complete|entire|large|big|heavy|long|wide|extended|maximum) (?:coverage|suite|set|tests?|checks?|battery|pass|run)|kitchen sink',
  Su:'units?|focused|targeted|narrow|light(?:weight)?|minimal|smoke|(?:quick|short|small|smaller|fast|basic|little|limited|lean|tiny) (?:suite|checks?|tests?|pass|run|coverage|set|ones?)'
}
const lex = new RegExp('\\b(?:'+Object.entries(terms).map(([k,v])=>'(?<'+k+'>'+v+')').join('|')+')\\b','g')
const neg = /\b(?:nothing|non|no|never|not|neither|without|isnt|dont|cannot|zero|avoid|skip|drop|ignore|forget|scratch|cancel|instead of|rather than|free (?:from|of)|anything but)(?: +\w+){0,5}$/
const hist = /\b(?:yesterday|previous(?:ly)?|before|formerly|back then|used to|earlier|last (?:time|week|month|one|ticket|change|run|build|job|request|patch|pr)|old (?:one|change|ticket|run|example|request|plan|changeid)|unlike|history|historical|in the past|originally|example|prior (?:one|ticket|change|run)|ignore|disregard)\b/
function parse(text) {
  const z={}
  let context='',prev='',leadin='',correct=false
  const t=text.replace(/\b[A-Z]+-\d+\b/g,' changeid ').toLowerCase()
    .replace(/[’']/g,"'").replace(/can't|won't|couldn't/g,'cannot').replace(/n't/g,' not').replace(/'s\b/g,' is')
    .replace(/\+1/g,' plus one ').replace(/[^a-z0-9.,!;?+]+/g,' ').replace(/\bnot (?:only|just)\b/g,'')
    .replace(/\b(?:i )?(?:have not heard|do not know|no idea|not sure) (?:whether|if) (?:the )?audit (?:passed|failed|cleared)/g,'audit unknown')
    .replace(/\b(?:read ?me|documentation|docs?|manual|guide) (?:for|about|on) (?:the )?(?:api|source|code|dependencies|package)/g,'docs')
    .replace(/\bleave (?:the )?code alone/g,'')
    .replace(/\b(?:was going to ask for|meant to ask for)/g,'previously')
    .replace(/\b(flaky|urgent|cloud|local|offline|private|full|unit)\s*\?\s*no\b/g,'not $1')
    .replace(/\b(?:however|but|except|now|currently|today|this time|for this (?:one|ticket|change)|the current|in fact|actually|correction|i mean|make that|scratch that|turns out)\b/g,';newfact ')
  for(let s of t.split(/[,.;!?]+/)) {
    s=s.trim()
    if(!s)continue
    if(s.startsWith('newfact'))correct=true
    if(hist.test(s)){
      context='';leadin=''
      s=s.split(hist)[0].split(/\b(?:had|was|were|has been|have been|used to)\b/)
      if(s.length<2||/^\s*for\b/.test(s[1]))continue
      s=s[0].trim()
    }
    let end=0,carry=false
    for(const m of s.matchAll(lex)) {
      const x=Object.keys(m.groups).find(k=>m.groups[k])
      let [k,v='']=x
      const b=s.slice(end,m.index).trim(),a=s.slice(end=m.index+m[0].length).trim()
      const pre=(leadin+' '+b).trim()
      leadin=''
      const mod=neg.test(pre)||carry&&/^(?:or|nor|and|a|an|any| )*$/.test(b)
      carry=mod
      if(x==='AU'||x==='RV'||x==='TS'||x==='RA'){
        context=x[0]
        if(x==='RA'&&!mod&&!/\b(?:require|requires|need|needs|waiting for|seeking|pending|awaiting|asking for)\b/.test(pre))z.R='c'
        if(mod&&context!=='T')z[context]=''
        if(x!=='TS'&&/^(?:is |was )?(?:a )?(?:yes|no)\b/.test(a))z[context]=a.includes('yes')?'c':'f'
        if(x!=='TS'&&/\b(?:pending|awaiting|waiting (?:for|on))$/.test(pre))z[context]='p'
        if(x!=='TS')carry=false
        continue
      }
      if(k==='A'||k==='R'){
        const target=/^(?:(?:the|our|its|my|their|on|for|an|a) )*(audit|review|approval|tests?|build|check)\b/.exec(a)?.[1]
        const who=context||target&&(({audit:'A',approval:'R',review:'R'})[target]||'T')
        if(k==='A'&&who==='T'){
          if(v==='f'&&/^(?:every so often|randomly|sometimes|intermittently|occasionally)/.test(a))z.F='1'
          continue
        }
        if(k==='A'&&who==='R')k='R'
        if(k==='R'&&who==='A'&&/^(?:rejected|accepted|approved|denied)$/.test(m[0]))k='A'
        if(!who&&!target&&(!v||/^(?:open|running|waiting|ok|okay|good|fine|positive|bad|negative|went through|successful)$/.test(m[0])))continue
        if(/\b(?:id|identifier|changeid|number|kind|type|runner|suite)$/.test(pre)&&!target&&v==='p')continue
        context=''
      }else if(k!=='I'&&!(context==='T'&&k==='F'))context=''
      if(x==='Dl'){z.L='';continue}
      if(x==='Ds'){z.S='';continue}
      const off=/^(?:(?:is|are|was|flag|has been|have been|got|has|can be) )*(?:false|off|gone|resolved|fixed|removed|lifted|disabled|absent|no longer|not (?:an? )?(?:issue|problem|available|ready|present|needed|requested|wanted)|(?:not )?ruled out)\b/.test(a)
      if(mod||off){
        if('BFCPOU'.includes(k))z[k]=v?'':'1'
        else if(z[k]===v||k==='I')z[k]=''
        continue
      }
      if(k==='K'){
        if(!correct&&z.K&&('dspa'.indexOf(z.K)>'dspa'.indexOf(v)||z.K==='p'&&v==='a'))continue
        correct=false
      }
      z[k]=v
      prev=k
    }
    const tail=s.slice(end).trim()
    if(end===0&&/^newfact(?: (?:no|sorry))?$/.test(s)&&prev)correct=true
    leadin=neg.test(tail)?tail:''
    if(!/\b(?:and|or|nor|is|was|are|the)$/.test(tail)&&end===0&&!s.includes('newfact'))context=''
  }
  return z
}

function gate(z,h) {
  if(z.B||z.A==='f')return 'stop'
  if(z.I!=='1'||!z.K||!z.A)return 'ask'
  if(z.A==='p'&&(h||z.K!=='d'))return 'stop'
  if(z.K==='p'||h&&z.K==='a'){
    if(z.R==='f')return 'stop'
    if(z.R!=='c')return 'ask'
  }
  return null
}
export function guard(text,desk) {
  return gate(parse(text),desk==='Harbor')
}
export function ordinary(text,desk,suite,runner) {
  const z=parse(text),h=desk==='Harbor',g=gate(z,h)
  if(g)return g
  const dep=z.K==='p',src=z.K==='s'
  const full=z.F||dep||z.K==='a'||src&&h&&z.U||
    (z.S?z.S==='f':src&&(h||!z.C&&!z.U)&&suite==='full')
  const cloud=!z.P&&!z.O&&(h||!dep)&&(z.L?z.L==='c':h&&full||runner==='cloud')
  if(h&&dep&&!cloud)return 'stop'
  return 'run '+(full?'full ':'unit ')+(cloud?'cloud':'local')
}
