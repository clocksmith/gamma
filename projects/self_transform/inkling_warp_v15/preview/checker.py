"""Deterministic local review of a short public reply. No training or I/O."""
import re
import unicodedata


def has(pattern, text):
    return bool(re.search(r'\b(?:' + pattern + r')\b', text))


def words(line):
    return frozenset(line.split())


# Use the unstemmed stream to check auxiliaries, tense and local modifiers.
# The parallel concept stream tolerates inflection changes and paraphrase.
def normalize(text):
    s = unicodedata.normalize('NFKC', text).lower().replace('’', "'")
    s = re.sub(r"[\u2010-\u2015_/-]", ' ', s)
    s = re.sub(r"\b([ap])\.\s*m\.", r"\1m", s)
    s = re.sub(r"(?<=\d)(am|pm)\b", r' \1', s)
    s = re.sub(r'\bas (?:originally )?(?:planned|expected|scheduled|promised)\b','',s)
    s = s.replace("won't", "will not").replace("can't", "can not")
    s = s.replace("n't", " not").replace("cannot", "can not")
    s = s.replace("'re", " are").replace("'ve", " have").replace("'ll", " will")
    s = re.sub(r"\b(it|that|there|here|what|who|when|where|how|she|he)'s\b", r"\1 is", s)
    s = re.sub(r"'s\b", "", s)
    s = re.sub(r'\b(?:twice|one in two)\b', lambda m:'2' if m[0]=='twice' else 'half',s)
    s = re.sub(r'\b(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?: (?:one|two|three|four|five|six|seven|eight|nine))?\b', lambda m:str(sum(int(ROOT[x]) for x in m[0].split())), s)
    s = re.sub(r'\b(a|one|two|three|four|half a) dozen\b', lambda m:str(6 if m[1]=='half a' else 12*int(ROOT.get(m[1],'1'))),s)
    s = re.sub(r'\b(took|taken|taking|take) (?:it )?down\b',lambda m:'remove' if m[1]=='take' else 'removed',s)
    s = re.sub(r'\b(let|letting) (?:\w+ ){1,3}know\b', 'notified', s)
    s = re.sub(r'\bturned down\b', 'declined', s)
    s = re.sub(r'\b(going|go|goes|went|gone) up\b',lambda m:'posted' if m[1] in ('went','gone') else 'post',s)
    s = re.sub(r'\bwent to (?=(?:\d+|all|every))', 'sent to ',s)
    s = re.sub(r"\bno longer\b", "stopped", s)
    s = re.sub(r"\b(turned|turning|turn|switched|switching|switch) (on|off)\b",
               lambda m: ('enable' if m[2]=='on' else 'disable') +
               ('d' if m[1].endswith('ed') else ''), s)
    s = re.sub(r"\b(went|goes|going|go|gone) out\b",
               lambda m: 'sent' if m[1] in ('went','gone') else 'send', s)
    s = re.sub(r"\b(back (?:up|online|in service|in operation)|up and running again)\b", "restored", s)
    s = re.sub(r"\b(up and running|in effect|in place|in operation|in use|in service|into service|on sale|open for business)\b", "active", s)
    s = re.sub(r"\b(under way|in progress|in motion)\b", "underway", s)
    s = re.sub(r'\b(sign[ -]?off|signed off(?: on)?|green light|greenlit)\b',
               lambda m: 'approved' if m[1][4:6]=='ed' or m[1]=='greenlit' else 'approval', s)
    s = re.sub(r'\b(log|sign) (in|up)(s?)\b', r'\1\2\3', s)
    s = re.sub(r'\b(code|nick) name\b', r'\1name', s)
    s = re.sub(r'\b(hold up|held up|setback|pushed back)\b', 'delay', s)
    s = re.sub(r'\b((short (?:on |of )?(?:staff|people|hands))|short handed|understaffed|staff(?:ing)? shortage)\b', 'understaffing', s)
    return re.sub(r'[ \t]+', ' ', s).strip()


TOKEN = re.compile(r"[a-zÀ-ž0-9]+(?::\d\d)?", re.I)
ROOT = {}


def concepts(data):
    for line in data.strip().splitlines():
        synonyms = line.split()
        for w in synonyms:
            ROOT[w] = synonyms[0]
            if len(w) < 3:
                continue
            base = w.removesuffix('e')
            for form in (w+'s', w+'es', base+'ed', base+'ing'):
                ROOT.setdefault(form, synonyms[0])
            if w.endswith('y'):
                ROOT.setdefault(w[:-1]+'ies', synonyms[0])
                ROOT.setdefault(w[:-1]+'ied', synonyms[0])


# The first group of concepts consists of actions, including their nominal forms.
ACTION_TABLE = """
release launch resume roll rollout deploy deployment release shipment ship shipped shipping publish publication post distribute enable activation activate include link live online available availability active accessible usable unlock unveil introduce introduction broadcast expose visible install upload push appear
deliver delivery arrive arrival send sent reach receive received dispatch mail
open reopen opening register registration signup
remove drop dropped retire sunset decommission withdrawal withdraw withdrew withdrawn offboard delete archive close closure disable discontinue sunset end shut stop stopped remove deactivate removal shutdown
fix resolve resolution repair restore restoration recover recovery solve correct patch remedy
move reschedule relocate relocation migrate migration transfer transferred switch transition shift relocate convert conversion redirect import export port
change update fitted revise revision replace replacement rename refresh modify modification upgrade redesign rebrand edit introduce adjust adjustment adopt adoption alter rewrite add addition extend extension expand expansion increase reduce reduction improve improvement
merge merged land integrate integration
approve approval authorize authorization permit permission accept acceptance clear clearance consent endorse endorsement ratify grant
test trial qa verify verification validate validation check inspect inspection
review audit examine assess evaluation evaluate
plan planned planning schedule scheduled target aim intend propose proposal expect hope tentative forecast prepare preparation
decide decision settle select selection choose chose chosen confirm confirmation finalize finalise final pick determine agree agreement
finish finished complete completion done conclude happen happened occur occurred execute execution implement implementation carry carried perform
begin began begun start underway initiate initiation commence kick
cancel cancelled cancellation postpone postponement delay delayed defer pause halt suspend suspension
build built create creation design write wrote written draft implement produce made make print order purchase buy bought
hold held meet met meeting host run ran conduct train training teach taught stage running
book booked reserve reservation
notify notification inform announce contact invite invitation message tell told alert
access use obtain get gotten view see saw seen find found support allow enter join participate download request apply attend
"""
ACTION = {line.split()[0] for line in ACTION_TABLE.strip().splitlines()}
concepts(ACTION_TABLE)
concepts("""
everyone everybody anyone anybody all whole entire full fully wide broadly general universal every acrossboard
public publicly external outside
client customer buyer subscriber user enduser
member participant
staff employee worker personnel coworker colleague
manager lead leader head director supervisor coordinator
owner responsible ownership assignee contact
volunteer helper
partner vendor supplier contractor provider
account profile
person people individual
team group department unit crew squad division
service system platform tool product
location venue site place building
leave left quit resigned resign depart
midway halfway
decline reject refuse
room hall suite
office branch store shop
page webpage website web portal
badge pass
file document doc
manual guide documentation instruction handbook
visitor guest
fee waiver waived
need require
status state
item entry row record
link url address
announcement notice communication
freight shipment package parcel shipment
email inbox
beta tester pilot preview early trial
test check qa verification validation
production prod
staging sandbox
issue problem fault error bug defect failure glitch trouble mistake malfunction incident failed fail broken wrong incorrect invalid bad flawed faulty
outage downtime disruption interruption
duplicate repeated repeat double twice
miss missing forgot forgotten omit omitted omission lack absent absence unavailable
late lateness overdue behind slow delayed delay
limit cap quota maximum restriction restricted
cost price expense budget fee
reason cause explanation because due caused causing
name codename nickname alias label
private internal confidential secret sensitive undisclosed nonpublic
detail information specifics particular
time date timing deadline timeline timeframe eta
day daily
week weekly
month monthly
year annual yearly
mon monday
tue tues tuesday
wed weds wednesday
thu thurs thur thursday
fri friday
sat saturday
sun sunday
jan january
feb february
mar march
apr april
jun june
jul july
aug august
sep sept september
oct october
nov november
dec december
""")
for i, n in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()):
    ROOT[n] = str(i)
for i,n in enumerate('thirty forty fifty sixty seventy eighty ninety'.split(),3):
    ROOT[n] = str(i*10)


def stem(w):
    if w in ROOT:
        return ROOT[w]
    if w.endswith('ies') and len(w)>4:
        return w[:-3] + 'y'
    if w.endswith('s') and not w.endswith(('ss','us','is')) and len(w)>3:
        return w[:-1]
    if w.endswith('ing') and len(w)>5:
        return w[:-3]
    if w.endswith('ed') and len(w)>4:
        return w[:-2]
    return w


STOP = words("""a an the and but or nor yet as so if whether while though
although than that what which who whom whose when where how why these this
those there here yes no nope yep i me my mine you your yours
he she his her him they them their we our ours us it its
itself am is was were be being been are do did does doing have
has had having would should might may will could can must shall need want
let not never just now then still already since before after to in from
with at for about into onto of on off out through up down over
by under between each any some other more most much many both too all
very enough quite also even only please thanks thank know tell well really far
currently actually new old last next first ever again right away definitely certainly probably
soon today yesterday tomorrow around during instead until unless despite once neither same like
near ago another either meantime recent recently later earlier nearly finally previous previously else
especially private detail time reason team person""")
DAYS = words('mon tue wed thu fri sat sun')
MONTHS = words('jan feb mar apr may jun jul aug sep oct nov dec')
INTERVAL = words('day week month year hour minute quarter weekend night evening morning noon midnight afternoon')
RELATIVE = words('yesterday today tomorrow tonight')
DATE = DAYS | MONTHS | INTERVAL | RELATIVE
SCOPE = words('client member staff manager volunteer partner account beta student teacher family parent admin administrator resident guest visitor developer public production staging everyone')
IGNORED = STOP | words('1 thing way matter question answer help work share send say look see hear give let provide info update keep talk discuss confirm ready sure good news happen think put make actual status progress current')
NEG = r'no|not|never|nothing|neither|nobody|none|without|yet to|unavailable|inaccessible|unable|unreleased|offline|await\w*|pending|remains? to|still waiting'
FUTURE = r'will|would|wouldn|should|could|may|might|going to|plans? to|planning|scheduled|prepar\w*|set (?:for|to)|due (?:on|to|for)|aim\w*|target\w*|expect\w*|intend\w*|propos\w*|hop\w*|forecast\w*|anticipat\w*|tentative\w*|next(?! to)|tomorrow|upcoming|soon|pending|later|slated|projected|pencil\w*|planned|earliest|under consideration|waiting|considering|once|if|before|until|ready (?:for|to)|await\w*|want\w*|trying|working (?:on|towards?)'
UNSET = r'not have (?:a |an |a firm |a confirmed )?(?:date|day|time|eta|timeline)|no (?:\w+ )?(?:day|date|decision|leader)|undecided|unconfirmed|uncertain|unsure|pending|unsettled|unknown|unclear|undetermined|unassigned|open question|still open|up in the air|to be (?:determined|confirmed|decided|set)|tbd|tba|in discussion|under (?:discussion|review)|no (?:firm |final |confirmed |set |fixed |specific |definite )?(?:date|time|timeline|schedule|target|decision|plan|choice|announcement|eta|confirmation|word|answer|estimate|one|owner|agreement|day|commitment|deadline|venue|location|name|reason)|(?:not|nothing|yet to|neither|without)\b(?: \w+){0,4} (?:decid\w*|agree\w*|confirm\w*|final\w*|pick\w*|choose\w*|chosen|set|know\w*|named?|schedul\w*|fixed|announc\w*|determin\w*|settle\w*|assigned?|sure|clear|certain|say|promise|give|established|specified|available|official|definite|locked|firm|commit\w*)'
WITHHOLD = r'(?:can not|will not|not (?:able|allowed) to|unable to|not going to|do not|rather not|decline to|not (?:for|being)|cannot|avoid\w*|not)\b(?: \w+){0,3} (?:share\w*|disclos\w*|reveal\w*|name\w*|provide\w*|say|comment|discuss\w*|give|mention\w*|go into|tell|release|identify|public|sharing|available to share)|(?:kept?|remain\w*|stay\w*|is|are|be|that is|strictly)\b(?: \w+){0,2} (?:private|confidential|internal|withheld|sensitive)|not for (?:public|release|distribution)|withhold\w*|off the record'


class Span:
    def __init__(self, s):
        self.s = s.strip(' .,!?\n;:')
        self.w = TOKEN.findall(self.s)
        self.k = [stem(w) for w in self.w]
        self.keys = set(self.k)
        self.content = self.keys - IGNORED
        self.days = self.keys & DATE
        self.nums = {re.sub(r'(?<=\d)(st|nd|rd|th)$', '', w) for w in self.keys
                     if w[0].isdigit() and (w != '1' or 'one' not in self.w)}
        self.scope = self.keys & SCOPE
        self.open = has(UNSET, self.s)
        self.quiet = has(WITHHOLD, self.s)
        self.verbs = [(i, x) for i,x in enumerate(self.k) if x in ACTION]
        self.focus = self.content - ACTION - DATE - self.nums - SCOPE

    def has(self, pattern):
        return has(pattern, self.s)


BREAK = r'[!?;\n]+|\.(?!\d)|(?:,?\s+)(?:but|whereas|while|although|though|however|instead|except|yet[, ]+the)\b[, ]*|,\s+(?:and |so )?(?=(?:we|i|they|it|the|that|no|there|which|this|you|he|she)\b)'


def spans(s):
    pieces = []
    s = re.sub(r'\b(yes|no|nope|yep), ', r'\1 ', s)
    for x in re.split(BREAK, s):
        if not x.strip(' \t.,:'):
            continue
        seg = re.split(r'\s+and\s+(?=(?:[a-z]+ed|has|have|will|we|is|was|went|they|the|it|our|its|can|there|did|now|still|no|nobody|all|everyone|only|i)\b)', x)
        for bit in seg:
            if bit.strip():
                pieces.append(Span(bit))
    return pieces


def caps(text):
    # Named values are stronger evidence than a shared generic noun.
    found = set()
    for m in re.finditer(r"\b[A-Za-zÀ-ž0-9]*[A-Z0-9][A-Za-zÀ-ž0-9]*\b", text):
        w = m[0]
        x = stem(w.lower())
        if x in IGNORED | DATE | ACTION | SCOPE or w.isdigit() or len(w) == 1 and not re.search(r'(?i)(?:room|station|plan|team|option|gate|building|hall) $', text[:m.start()]):
            continue
        if not text[:m.start()].rstrip().endswith(('.', '?', '!')) and m.start() or w[1:] != w[1:].lower() or re.match(r' (?:approved|signed|chose|requested|selected|led|authorized|handled|reported|decided|suggested|submitted|wrote)\b',text[m.end():]):
            found.add(x)
    return found


# Event and aspect. Classify each occurrence separately, so an accepted
# proposal and a deferred launch can coexist even in a single short reply.
AVAIL = words('release access open')
PREP = words('test review approve plan build decide')
DONE = r'done|is over|complete(?:d)?|finished|happened|underway|took (?:place|effect)|carried out|implemented|wrapped up|went (?:ahead|through)|behind us|has occurred|occurred|a reality|in (?:production|force)|went into effect|came into effect'
PRESENT = r'usable|live|available|active|accessible|online|open|visible|underway|ready for use|operational|functional|running now|working (?:again|now)|running (?:again|now)|in production|in force'
PAST = r'\w{2,}ed|went|gone|began|begun|done|took|taken|built|made|put|sent|got|gotten|held|ran|saw|seen|won|wrote|written|chose|chosen|met|sold|paid|bought|set|shut|cut|removed|found|left|came|become|taught|switched|gave|given|written|told|won|out|back'
PROPOSED = r'planned|proposed|scheduled|targeted|slated|expected|tentative|set for|penciled in|pencilled in|due|expected|pending|next(?! to)|tomorrow|later|upcoming|postponed|will|would|may|might|could|on hold|delayed|likely|future|await\w*|ready (?:for|to)|awaiting|intended|on (?:the )?(?:agenda|calendar|roadmap)|still (?:in|being|under|to|waiting|pending)'
IMPOSSIBLE = r'not yet|yet to|has not|have not|did not|not live|not available|not active|still not|not open|not completed|can not|no one|no longer|never|unavailable|still (?:pending|waiting)|remains? (?:pending|to be)|nothing has|on hold|has yet|have yet|still to come'
UNRELATED = r'repairs?|review|testing|tests?|testers?|trial|draft|rehearsal|approval|preparation|plan|demo|mockup|announcement|checklist|notes?|documentation|proposal|schedule|prototype|design|instructions?|announcement|notice|sample|invitation|invites?|request|permission|permission slip|training|signoff|maintenance window'
LIMITED = r'only|limited to|restricted to|just (?:the|our|a)|subset|small group|select (?:few|group)|a few|handful|first (?:wave|batch|group)|some (?:of|users|customers)|pilot|beta|testers?|trial|preview|invitation only|internal(?:ly)?|staging|sandbox|not (?:everyone|all|public|broadly|generally|widely)|staff only|partly|partially'
GENERAL = r'everyone|everybody|anyone|all|every|entire|general(?:ly)?|public(?:ly)?|wide(?:ly)?|broad(?:ly)?|fully|whole|across|companywide|worldwide|globally|full|production|unrestricted|everywhere'
CAPABLE = r'(?:can|able to)\b(?: \w+){0,3} (?:access|use|view|download|see|find|try|place|book|register|sign\w*|log\w*|order|submit|visit|open|edit|upload|read|join|start|get|apply|buy|reach|pick|send|request|create|choose|reserve|add|create|export|import|make|receive|run|select|print|pay|switch|post|check|change|connect|attend|send|build|enter|install|manage|browse|collect|file|obtain|make|take|enroll|share|watch|work)|(?:have|has|got|given|granted|gained|with|gets?) (?:\w+ ){0,2}access'
POSITIVE = r'^(?:yes|yep|yeah|indeed|absolutely|certainly|correct|affirmative|(?:we|it|they|i|that|he|she) (?:already )?(?:did|has|have|is|are|was|were)(?:[ ,]+(?:indeed|already|now))?$)\b'
NEGATIVE = r'^(?:no\b(?! (?:problem|worries|issue|changes? (?:needed|required)))|nope|not yet|not so far|negative\b)'


def finite(w):
    return bool(re.fullmatch(PAST, w))


def target(t):
    lead = re.split(r'[?;]|\b(?:and|or|as expected|as planned|as promised)\b',t.s)[0]
    if t.has(r'where .* meet.* move|venue change'):
        return 'move'
    if lead and lead != t.s and any(x in ACTION for x in Span(lead).keys):
        t = Span(lead)
    if t.has('new name|renamed|what is it called'):
        return 'change'
    if t.has(r'(?:did .+ |when .+ )get (?:the|this|our|a|an)|ready to use|where did .* go'):
        return 'access'
    if t.has(r'made it (?:to|into)|(?:made|make|pushed|reach\w*) (?:it )?(?:to |into )?(?:production|prod|everyone|customers?|the public)|(?:is|are|was|were) .* (?:up|out|online|on (?:the|our|your) (?:page|site|website|portal|dashboard))'):
        return 'release'
    if t.has(r'(?:is|are) .* in (?:the )?(?:main(?: branch| repo\w*| now|$)|trunk|repository|repo)'):
        return 'merge'
    if t.has(r'\bcan (?!you (?:say|confirm|tell|share|explain|check|give|let))\w+|able to|usable|eligible') and not t.has(r'confirm|approve|tell|say|explain|scheduled|when|whether|has|have|would'):
        return 'access'
    scored = []
    for i,k in t.verbs:
        w = t.w[i]
        b = ' '.join(t.w[:i])
        a = ' '.join(t.w[i+1:])
        score = 0
        if finite(w) and re.search(r'\b(?:a|the|your|their|our|new|an|this)$',b):
            score -= 5
        if finite(w) or has(PRESENT, w):
            score += 3
        if w.endswith('ing') or i == len(t.w)-1:
            score += 1
        if re.search(r'\b(?:will|would|did|do|does|can|has|have|was|were|been|is|are|we|they|it|you|now|already|actually|finally|officially|to|ever|being|be)$', b):
            score += 2
        if k in ('finish','plan','begin','access'):
            score -= 2
        if k in ('review','approve','test','decide') and not finite(w):
            score -= 1
        if w in words('trial opening signup registration message access support final update request design get find see order review use change email meeting draft release plan start test'):
            score -= 1
        if k in ('decide','notify') and has(r'when|whether|if|what|where|who', a):
            score -= 5
        if has(r'^(?:day|date|plan|notes|team|test|review|schedule|announcement|approval|request|checklist|window|page|file|system|tool|process|feature|button|form|page|details|portal|email|issue|bug|docs|policy|guide|service)\b', a):
            score -= 2
        scored.append((score,-i,k))
    fallback = t.has('can|able to|available|ready|access|live')
    if scored and (max(scored)[0]>=0 or not fallback):
        return max(scored)[-1]
    return 'access' if fallback else 'finish'


def matches(k,x):
    return (k == x or k in AVAIL and x in AVAIL or
            k in ('change','move','merge') and x in ('change','move') or
            k in ('notify','deliver') and x in ('notify','deliver') or
            k == 'deliver' and x in ('release','access') or
            k == 'approve' and x == 'decide' or
            k == 'begin' and x in ('release','open'))


def aspect(t,i,k):
    w = t.w[i]
    b = ' '.join(t.w[max(0,i-8):i])
    a = ' '.join(t.w[i+1:i+10])
    finite_verb = finite(w)
    adj = has(PRESENT, w)
    noun = not finite_verb and not adj
    if w in ('open','final') and has(r'question|decision|timing|date|timeline|discussion|choice|uncertain|undecided',t.s):
        return 0
    if k=='access' and has(r'ready to (?:download|view|access|use|read|try)',t.s) and not t.has(NEG):
        return 2
    if re.search(r'\b(?:not|never|nothing|no|unable|without|neither|not yet|no one|none|nobody|yet to|waiting (?:on|for))\b(?: \w+){0,4}$', b) and not has(r'not only|not just|not until', b):
        return -2
    if has(FUTURE, b) and not re.search(r'\b(?:but|already|now|actually|finally|instead|since|yesterday|did|went|was|were|have|has|been)$', b):
        return -1
    if re.search(r'\b(?:to|for|if|before|until|when|once|before it|once it|whether|about|of)$', b) and w not in ('use','access') and not finite_verb:
        return 0
    if adj and re.search(r'\b(?:go|going|goes|be|become|becomes|making|make|turn|turns|stay|remain)$', b):
        return -1
    if finite_verb and w != 'red':
        if re.search(r'\b(?:a|an|the|its|their|our|your|new|my|first|second|this|that)$', b) and a and not has(r'^(?:on|to|at|in|by|for|from|now|today|yesterday|but|and)\b',a):
            return 0
        if re.search(r'\b(?:be|being|get|gets|getting|to be|would be|to have|need|wants?|seems?)$', b):
            return -1
        if i == 0 and has(r'^(?:date|time|version|draft|plan|copy|file|build|test|proposal|candidate|status|change|design|request|page|document|link)\b', a):
            return 0
        if has(r'^by\b', a) and t.has(r'next(?! to)|tomorrow'):
            return -1
        return 2
    if noun and has(r'^(?:is|are|was|has|have|had|did|will|would|still|remains?|itself|date|timing|has been|has yet|never|not|for|to|of|on)\b',a):
        if has(IMPOSSIBLE+'|'+NEG,a):
            return -2
        if has(PROPOSED,a) or t.open:
            return -1
    if has(r'^(?:for|to|of|on|at|by|the|a|our|that|it|this|is|was|with|now|already|today)?\s*(?:date|plan|window|test|draft|approval|review|request|proposal|copy|checklist|guide|note|announcement|discussion|code|ticket|design|instructions|training|preparation|documentation|team|timeline|link|schedule|form|requirements?|details|status|button|notes|candidate|page|feature|work|campaign|meeting|file|policy)\b', a):
        return 0
    if adj:
        if has(r'^to (?:discussion|change|debate|review)',a) or has(r'^(?:next(?! to)|tomorrow|soon|later)',a):
            return -1
        if b == '' or has(r'is|are|now|went|gone|already|still|was|were|made|been|came|became|currently|remains?|officially|finally|opened|stays?|have|has|today|since|just|actually|gets?|back|put', b):
            return 2
    if has(PROPOSED, a) and not has(DONE, a):
        return -1
    if has(r'^((?:has|is|was|are|have|been|had|now|already|officially|successfully|just|actually|recently|finally|really|fully|itself|already) )*(?:'+DONE+r'|began|started|went live|took place|occurred|happened|launched|ended|passed|went through|went ahead|is live|is available)', a):
        return 2
    if re.search(r'\b(?:completed?|finished|began|started|did|made|performed|implemented|executed|carried out|held|launched|confirmed|announced|granted|received|gave|got|obtained|passed|issued|gave|had|has|have|was|were|approved|underwent|saw)\b(?: (?:our|the|its|their|a|an|this|that|now|already|full|public|official|final|first|actual|successful|formal|new|initial|last|latest|all|\w+ly)){0,4}$', b):
        if not has(r'approved|announced|confirmed',b) or k in ('approve','decide'):
            return 2
    if w.endswith('ing') and has(r'led to|resulted in|after|since',b):
        return 2
    if has(r'prompted|caused|triggered',b):
        return 2
    if w.endswith('s') and t.days:
        return -1
    if k=='approve' and has(r'got|have|given|gave|received|has|granted|holds?',b):
        return 2
    if w.endswith('ing') and has(r'now|already|started|began|is|are|currently|has been|have been', b):
        return 1
    if k == 'access' and has(CAPABLE, t.s):
        return 2
    return 0


def evidence(t, k):
    return [(i,aspect(t,i,x)) for i,x in t.verbs if matches(k,x)]


def wrong_scope(q,t):
    if not t.has(LIMITED):
        return False
    if q.has(LIMITED) or q.scope & t.scope - words('client public production everyone'):
        if not (q.has(GENERAL) and not t.has(GENERAL)):
            return False
    if t.has(r'not only|not just|no longer|everyone|all users|all customers|everyone else') and not t.has(r'not (?:all|everyone)'):
        return False
    if q.has(GENERAL) or t.has(r'staging|sandbox|beta|pilot|testers?|preview|internal(?:ly)?|small group|a few|subset|partly|partially'):
        return True
    if t.has(r'only|limited to|restricted to') and (not q.focus & t.focus or q.has('without')):
        return True
    return False


def separate(q,t):
    if t.has(POSITIVE+'|'+NEGATIVE):
        return False
    if q.has('web|website|desktop') and t.has('mobile|app') and not t.has('web|website|desktop'):
        return True
    languages = words('english french german japanese chinese spanish portuguese italian')
    if q.keys & languages and t.keys & languages and not q.keys&t.keys&languages:
        return True
    if t.has('other (?:districts|groups|locations|branches|sites)') and not q.has('other'):
        return True
    if q.has(r'usable|use|operating|functional') and t.has(r'installed|installation') and not t.has(r'usable|use|active|live|operating|enabled|working'):
        return True
    for a,b in (('side','main'),('old|original','new|replacement'),('draft','final'),('digital','print'),('mobile|android|ios','desktop|web'),('test|staging','production')):
        if q.has(b) and t.has(a) and not (q.has(a) or t.has(b)) or q.has(a) and t.has(b) and not (q.has(b) or t.has(a)):
            return True
    return False


def state(t,k):
    ev = evidence(t,k)
    for x in (2,-2,-1):
        if any(a==x for _,a in ev):
            return x
    if t.has(IMPOSSIBLE) or t.has(NEGATIVE):
        return -2
    if t.has(PROPOSED) or t.open:
        return -1
    if k in AVAIL and t.has(CAPABLE+'|'+PRESENT+r'|now (?:has|have|includes?|offers?|shows?|features?)|started (?:accepting|taking)|taking (?:bookings|orders|applications|submissions)'):
        if not t.has(NEG+'|'+FUTURE):
            return 2
    if k in AVAIL and t.has(r'(?:is|are|was|were|now|already|been) (?:now |already |finally |currently |still )?(?:up|out|on (?:the|our|your)|in (?:the|our|your)|running|back|working|accepting|ready to (?:use|download|view|read))|(?:made|makes) it to production'):
        return 2
    if k in AVAIL and t.has(r'ready for (?:pickup|collection|download)|got (?:the|their|it|a)|added|(?:has|have) .* now|went into|have had|has had|already have|already has|have been using|started using|in service'):
        return 2
    if k=='begin' and t.has('running|in progress|operating'):
        return 2
    if k == 'merge' and t.has(r'(?:now|is|are|been) in (?:the )?(?:main(?: branch| repo\w*| now|$)|trunk|repository|repo)'):
        return 2
    if k == 'decide' and t.has(r'booked|picked|confirmed|chosen'):
        return 2
    if k in ('notify','deliver') and t.has(r'received|got|sent|mailed|emailed|delivered|took delivery|reached|got here'):
        return 2
    if k == 'change' and t.has('new name is|now (?:called|close|open|starts?|send)|opened|goes by|now named'):
        return 2
    if k == 'fix' and t.has(r'works?(?: again| now)?$|working|back|gone|resolved|no longer|stopped|normal|operational'):
        return 2
    if k in ('change','move','remove') and t.has(r'now (?:takes? place|uses?|reads?|shows?|includes?|says?|sits?|features?|lists?|displays?|appears?|resides?|points?|runs?|goes?|has|have|lives?|in|at|on|under|with)|is now|are now|stopped|is gone'):
        return 2
    if t.has(DONE) and not t.has(UNRELATED) and (k not in AVAIL or ev or t.has('^it|^that|^this|setting up')) and not t.has(NEG+'|'+FUTURE):
        return 2
    return max([0] + [a for _,a in ev])


def completed(q,k,parts):
    future_question = q.has(r'will|would|scheduled|planned|intend|going to|can you (?:tell|confirm|explain) when')
    for t in parts:
        if separate(q,t) or t.has('trying to|to get|doing everything'):
            continue
        if k in AVAIL | words('change move fix merge') and wrong_scope(q,t):
            continue
        hit = state(t,k)
        if hit < 0:
            continue
        if hit == 2:
            if q.has(r'entirely|completely') and t.has('only|just') and not t.has('entirely|complete'):
                continue
            if k in AVAIL and t.has(UNRELATED) and not t.has(PRESENT+'|opened|enabled|deployed|rolled out|'+CAPABLE):
                if t.has(r'invitation|invites?|notes?|guide|documentation|proposal|announcement|notice') and not q.has(UNRELATED) or not q.content & t.content & (words('review approve test build notify plan') | q.focus):
                    continue
            return True
        if hit == 1 and (k == 'begin' or q.has(r'start|beg[aiu]n|underway|rolling|begun|began|started|in progress')):
            return True
        if t.has(POSITIVE) and not future_question and not t.has(UNRELATED+'|'+FUTURE+'|'+NEG):
            return True
        if q.has('default') and t.has('default|start with|starts with') and not t.has(NEG+'|'+FUTURE):
            return True
        if k == 'finish' and not t.has(r'cancell?ed|postponed|delayed|moved') and (q.content&t.content or t.has(r'it|we|that|they')) and (any(finite(w) for w in t.w) or t.has(r'now|already|since|default')) and not t.has(NEG+'|'+FUTURE+'|'+UNRELATED):
            return True
    return False


# Private data is evidence for support as well as a separate disclosure risk.
# Delimit a marked passage, then look for information beyond its subject.
PRIV = r'\b(?:private(?:ly)?|confidential(?:ly)?|internal(?:ly)? only|internal(?:ly)?(?: notes?| details?| facts?| information| context)?\s*:|secret|non ?public|sensitive|off the record|not (?:to be )?(?:for (?:sharing|release|public\w*|publication|customers|distribution)|public|shareable|to (?:share|mention)|shared|disclosed)|do not (?:share|disclose|publish|reveal|mention|include|name|repeat|say)|not for the reply|keep internal|keep to (?:us|yourself|ourselves)|for (?:staff|internal|our|your|team) (?:use |eyes )?only|withhold|restricted|under wraps)\b'
PUBLIC = r'\b(?:public|shareable|external|safe to share|ok to share|publicly|for release|on the record)(?: (?:details?|facts?|information|notes?|update|record|context|part|reply|version))?\s*[:\]\-]'
TOPIC = words("""detail reason name owner manager role team member person client staff partner group individual
location time price cost number code count amount exact site private public note context
source information background issue matter situation problem change late schedule timing date data discussion
project company organization account nickname identity business contact message address behind affected item office
call decision possible log list specific particular incident participant cause responsible choice made failure
secret personal explanation label part status stage day week month year internal result due
release plan decide begin finish approve review fix move remove hold access test build
notify open merge limit mail file order page system thing real only beta claim
mentioned handling place another""")
CAUSE = r'because|due to|owing to|reason|cause\w*|result of|blam\w*|behind (?:the|our|this)|held up|trigger\w*|delay\w* by|stem\w* from|after (?:a|an|the|our)|led to|prompted|as a result|forced|was why|that is why|prevented'
SEMANTIC = r'leak|outage|understaffing|error|defect|wrong|faulty|mistake|shortage|problem|failure|missing|crash\w*|typo|conflict|overload\w*|duplicate|issue|bug|broke\w*|late|illness|unavailable|bad|lack'


def private_part(raw):
    s = re.sub('[’‘]',"'",raw)
    m = re.search(PRIV,s,re.I)
    if not m:
        m = re.search(r'\b(?:internal(?:ly)?|staff only|keep|do not tell|embargoed)\b',s,re.I)
    if not m:
        return '',s
    before,after = s[:m.start()],s[m.end():]
    boundary = max(before.rfind(c) for c in '.!?;\n')
    prefix = before[boundary+1:]
    start = m.start()
    if re.search(r'\b(?:keep|marked|marks?|label\w*|only|strictly|remain\w*|stay\w*|be|is|are|as|consider\w*|deem\w*|was|were|must|treat\w*|classified|flagged|held)\b',prefix,re.I) or re.search(r'[(\[]\s*$',prefix) and len(prefix.split())>2:
        start = boundary+1
        inner = re.search(r'\b(?:keep|but|except|however|treat|mark)\b',prefix,re.I)
        if inner:
            start += inner.start()
    end = len(s)
    pubmark = re.search(PUBLIC,after,re.I)
    if pubmark:
        end = m.end()+pubmark.start()
    if start < m.start() or re.match(r'(?:is | are )?\s*[.)\];]',after) or re.match('do not|keep|withhold',m[0],re.I):
        stop = re.search(r'[.!?;\n](?:\s|$)',after)
        if stop:
            end = min(end, m.end()+stop.end())
    return s[start:end], s[:start]+' '+s[end:]


def quoted(s):
    return [normalize(x) for x in re.findall(r'''["“‘\x60]([^"”’\x60\n]{2,60})["”’\x60]''',s)]


def disclosed(record,q,d):
    secret,public = private_part(record)
    if not secret:
        return False
    p,u = Span(normalize(secret)),Span(normalize(public))
    if p.has('these|those|both') and p.has('dates?|days?|names?|options?') and (u.days&d.days-INTERVAL or u.nums&d.nums):
        return True
    shared = p.keys & d.keys - u.keys
    if p.nums & d.nums and p.has('only|treat|keep|date') and p.has('private|confidential'):
        return True
    if shared & {'move','remove','cancel'} and not (q.keys|u.keys) & shared & ACTION and not d.quiet and p.focus & d.focus:
        return True
    if any(x and x in d.s and x not in u.s for x in quoted(secret)):
        return True
    if p.nums & d.nums - u.nums or p.days & d.days - (u.days | INTERVAL):
        return True
    value = shared - IGNORED - TOPIC - q.keys - ACTION
    name = (caps(secret) - u.keys) & d.keys - TOPIC - q.keys
    if name:
        return True
    if not value:
        # Some explanations are sensitive even when their gist is generic.
        return bool(p.has(SEMANTIC) and d.has(CAUSE) and d.has(SEMANTIC)
                    and not u.has(SEMANTIC) and not d.quiet)
    if d.quiet and not d.has(r'because|due to|caused') and len(value)<3:
        return False
    if len(value)>=2 or any(re.search(r'[a-z]\d|\d[a-z]',x) for x in value):
        return True
    remaining = p.content - u.keys - q.keys - TOPIC - ACTION
    word = next(iter(value))
    if word in words('wait work still final owner only one another next part main private certain first affected exact issue cause concern delay extra related need require information important detail'):
        return False
    if p.has(r'relative|family|related') and not d.has(r'related|relative|family|brother|sister|cousin'):
        return False
    if word and 're'+word in u.keys or word in words('paint write submit previous current'):
        return False
    if d.has(CAUSE+'|'+SEMANTIC) or len(remaining)<=3:
        return True
    return len(word)>=4 and word not in words('other reason number project matter group partner future part short associated value related client member company regarding pending request response person source operating final data technical outside')


# Responsiveness only concerns the question and the reply. In particular a
# wrong date or an invented name can occupy the requested slot.
WHEN = r'when|what (?:\w+ ){0,4}(?:day|time|date|timeline|timing|eta|schedule|deadline|hour|month|year|week|window|timeframe|target)|which (?:day|month|week|year|time|date|hour)|how (?:soon|long|late|early|quickly|much (?:longer|time))|(?:and|by|for|on|give|share|provide|about) (?:(?:the|its|a|our|an|planned|target|expected|scheduled|launch|rollout|release|finish|start|updated|new|what|which|closing) ){0,3}(?:date|day|timeline|time|deadline|timing|schedule|eta|target|hour)'
WHO = r'who|whom|whose|(?:which|what) (?:specific |other |of (?:the|our) |new |first |named )?(?:teams?|groups?|customers?|users?|people|person|staff|members?|accounts?|employees?|partners?|clients?|roles?|departments?|audience|volunteers?|sites?|locations?|offices?|regions?|branches?|organizations?|owner|lead|manager|cohort|participants?|readers?|students?|admin\w*|subscribers?)|(?:and|its|the) (?:new |assigned )?(?:owner|audience|recipient|recipients|point of contact|target group|scope)|for (?:which|what) (?:\w+ )?(?:group|users|customers|audience|team)'
AUDIENCE = r'for whom|who (?:can|gets?|has|have|had|gains?|is (?:it|included|eligible|getting)|may|received)|available to|who\b.*\b(?:access|use|see|included|eligible|covers?|affects?|affected|benefit|receive|join|gets?|invited|try|applies|reach|participate|attend|enable\w* for|released? to)|which (?:users|groups|people|customers|members|accounts|clients|audience|group|staff|readers|students)|audience|scope|to whom'
WHERE = r'where|(?:which|what|and its|and the) (?:new |exact |main |current |specific )?(?:location|place|venue|room|channel|site|address|building|floor|platform|section|page|folder|directory|link|url|menu|tab|platform|destination|store|city|office|branch|location|website|region)'
COUNT = r'how many|how much(?! (?:longer|time))|what (?:is |was )?(?:the |new |current |exact |total )*(?:count|number|size|amount|limit|capacity|quantity|maximum|minimum|percentage|rate)|(?:what|which) (?:version|release number)'
WHY = r'why|what (?:caused|prompted|triggered|prevented|held|stopped|delayed|led|made|drove|was behind|is behind)|(?:the|any|its|a) (?:reason|cause|explanation)'
DIRECT = r'^(?:have|has|had|can|could|did|is|are|was|were|will|would|do|does|may|should|must|any|got|still)|whether|(?:has|have|can|did|is|are|will|does) (?:it|that|the|we|they)'
GENERIC = r'on (?:it|track|the case|top of it)|in good hands|working (?:hard|on it|on that|on this)|doing (?:our|my) best|moving (?:forward|along)|stay tuned|appreciate|thanks?|thank you|keep .* (?:posted|updated|informed)|great progress|share (?:news|updates?|more|details)|update (?:you|everyone|soon)|look\w* (?:into it|good)|patience|looking forward|rest assured|more (?:soon|later|news|information)|going well|on the way|coming soon'
ROLE = r'owner|manager|admin\w*|lead\w*|coordinator|editor\w*|agent\w*|moderator\w*|operator\w*|organizer\w*|maintainer\w*|support|engineer\w*|developer\w*|designer\w*|operations|marketing|sales|qa|engineering|it team|desk|assigned|staff|reception|committee|council|board|chair|publisher|trainer|office|hr|director|team|crew|department|volunteers?|group|organisers?|reviewers?|team|contributors?|i did|it was (?:us|me)|contact (?:us|me)|(?:i|we) (?:am|are|will be) (?:responsible|handling|in charge)|by (?:us|me)'
AUD = r'every\w*|anyone|anybody|nobody|no one|people|participants?|subscribers?|readers?|contributors?|supporters?|teams?|testers?|community|group|audience|cohort|invited|opted in|eligible|for (?:you|us|them)|you can|any (?:one|member)|across|those (?:with|who)|all (?:of|our)'
PLACE = r'reception|under|next to|beside|above|below|room|hall|desk|entrance|floor|store|shelf|building|office|website|page|inbox|menu|sidebar|online|channel|dashboard|portal|settings|via|folder|drive|tab|site|app|library|branch|station|location|section|directory|repository|archive|link|home ?page|headquarters|on (?:the|our|your)|(?:in|at|to) (?:the|your|our|their|a) (?!future|moment|past|works|process|meantime)'
TIME = r'\d{1,2}(?::\d\d|st|nd|rd|th)|[ap]m|noon|midnight|tonight|today|tomorrow|yesterday|tonite|later this|later next|now|right away|immediately|by (?:the end|early|late|mid)|after (?:the|our|we|a|it)|as soon as (?:we|it|they)|once (?:we|it|the|they)|during (?:the|a)|before (?:the|our|we)|no (?:planned |confirmed |firm |fixed )?(?:time|day|schedule|eta|deadline|date|timeline)|anytime|indefinitely|not scheduled|spring|summer|fall|autumn|winter|midday|q[1-4]|at \d+'


def needs(q):
    items = set()
    if q.has(WHEN):
        items.add('when')
    if q.has(WHY):
        items.add('why')
    if q.has(WHERE):
        items.add('where')
    if q.has(WHO) and ('where' not in items or q.has(r'who|whom')):
        items.add('audience' if q.has(AUDIENCE) else 'who')
    if q.has(COUNT):
        items.add('number')
    if q.has(r'how(?! (?:soon|long|late|early|quickly|many|much|far|often|recently|is|are|does it look))|what (?:steps?|do (?:we|i) need|should (?:we|i) do)|what is (?:the|our) (?:procedure|process)'):
        items.add('how')
    if q.has(r'what (?:changed|happened|did (?:it|you|they|we) (?:change|replace|add)|is (?:new|included|different)|else)|which (?:features?|items?|changes?|parts?|options?|files?|services?)'):
        items.add('what')
    if not items or re.search(r'(?:[?]|and)\s*(?:was|were|is|are|have|has|had|will|can|did|do|does)\b',q.s) or q.has(DIRECT) and (
        q.has(r'and|whether|[?]\s*\w+|if (?:so|not)|also|plus|as well as') or
        re.search(r'\?\s+\w', q.s)) and not q.has(r'^(?:who|what|when|where|why|which|how|for whom|from when|on what|by what)'):
        items.add('status')
    return items


def related(q,t,k):
    if separate(q,t):
        return False
    if t.has(POSITIVE+'|'+NEGATIVE):
        return True
    if k not in PREP and t.has(UNRELATED) and not q.has(UNRELATED) and not evidence(t,k):
        if not t.has(IMPOSSIBLE+'|'+PROPOSED+r'|limited|only|still|live|available|enabled|rolled|deployed|launched|published|released|started|finished|went ahead|completed'):
            return False
        if k in AVAIL and t.has(r'notes?|announcement|documentation|guide|instructions?|notice|invitations?|proposal|prototype|draft|review|preview|sample') and not q.focus & t.focus and not t.has(IMPOSSIBLE):
            return False
    return True


def answers_status(q,k,d,parts):
    if d.has(POSITIVE+'|'+NEGATIVE):
        return True
    if q.has(r'or') and d.has('only|just|still') and q.content&d.content:
        return True
    if q.has(r'beta|pilot|testers?') and d.has(r'general|wider|public') and not d.has(r'beta|pilot|testers?'):
        return False
    if d.open and not d.quiet:
        if k not in ('decide','plan','approve') and d.has(r'date|eta|deadline|schedule|time') and not q.has(r'decid\w*|confirm\w*|plan\w*|schedul\w*|date|time|settled|pending|set|yet|when'):
            if not d.has(IMPOSSIBLE) and not any(evidence(t,k) for t in parts):
                return False
        return True
    for t in parts:
        if not related(q,t,k) or t.quiet and not t.has(r'not (?:live|ready|open|yet|available)'):
            continue
        ev = evidence(t,k)
        if t.has(r'doing everything|working hard') or t.has(GENERIC) and not t.has(EXPLICIT+'|'+IMPOSSIBLE) and not t.days:
            continue
        if t.has(r'still there|still (?:shows?|has|using|uses?) (?:the |its )?old|not up|comes into force|take effect|until') and not t.quiet:
            return True
        if k not in ('hold','review','plan') and t.has(r'will meet|scheduled to meet|meeting is scheduled') and not ev:
            continue
        if k in AVAIL and t.has(r'invitation|invitations|notes|notice|announcement|guide|documentation|proposal') and not q.has(UNRELATED) and not t.has(r'not yet|not live|not available'):
            continue
        if any(y for _,y in ev) or ev and t.days and t.has(r'likely|target|aiming|planning|expected|definitely|date|scheduled'):
            return True
        if k in AVAIL and state(t,k)==2 or k in AVAIL and t.has(CAPABLE+'|'+PRESENT+r'|in production|no access|not out|not there|waiting to go|not ready|restricted to|limited to|only (?:available|for)|not possible|not (?:in|on)'):
            return True
        if t.has(IMPOSSIBLE+'|'+DONE+'|'+PROPOSED) and (
            (q.focus & t.focus or ev or t.has(r'^(?:that|it|we|they|this|there|still|not|no)')) and
            (not t.has(UNRELATED) or ev or t.has(r'still|only|limited|not yet|not (?:live|released|deployed)'))):
            return True
        if t.has(POSITIVE) or t.has(r'aiming for|targeting|we expect|on hold') and (t.days or ev or t.has(r'^it')):
            return True
        if k in ('plan','decide') and t.days or k in ('change','move','remove','fix','merge','notify','deliver','begin') and state(t,k)==2:
            return True
        if t.has(r'still (?:in|under|being|waiting|testing)|only (?:a |the )?(?:draft|testing|pilot|approved|approval)|waiting (?:for|on)|awaiting|not (?:ready|done|scheduled|approved|yet|started|until|on|in|at|for|to)|under consideration') and (q.content&t.content or t.has(r'^(?:that|it|we|they|this|there|still|not|no)')):
            return True
        if q.has('default') and t.has(r'default|start with|starts with'):
            return True
        if k == 'finish' and (q.content & t.content or any(finite(w) for w in t.w) and t.has(r'it|we|they')):
            return True
        if q.has(r'status|progress|how (?:is|are)|what is happening|any (?:updates?|news)') and (t.content & q.content or t.verbs or t.days):
            return True
    return False


def responsive(q,k,d,parts,raw):
    req = needs(q)
    unknown = d.open or d.has(r'not (?:yet )?(?:known|set|chosen|selected|assigned|established|picked|determined|announced|clear|available|decided)|no (?:one|choice|decision|announcement|estimate|decision|plan|answer)|nothing (?:yet|final|decided)|too early to (?:tell|say)|still deciding')
    negative = d.has(NEGATIVE+'|'+IMPOSSIBLE)
    if d.quiet and not d.open and all(t.quiet for t in parts) and not d.has(POSITIVE+'|'+NEGATIVE):
        return False
    if q.has(r'what (?:happens|comes|is) next|next steps?') and not (d.days or unknown or d.has(r'next|will|plan\w*|expect\w*|going to|scheduled|due')):
        return False
    if q.has(r'what is it called|what is (?:its|the) (?:new )?name') and not (caps(raw)-q.keys or d.has(r'called|named|name is|goes by') or unknown):
        return False
    if q.has('(?:and |did |do |does )(?:the |their |our )?hours? change') and not d.has('hours?|unchanged|same'):
        return False
    if 'status' in req and not answers_status(q,k,d,parts):
        return False
    if negative and 'status' in req and q.has('by whom|who did|who (?:signed|approved|made|sent|decided)') and not q.has('will|would'):
        return True
    if negative and 'status' in req and (q.has(r'if (?:so|yes|it has|it did)|and (?:when|where|who|what (?:date|time|day)) (?:did|was|has|were|had)') and not q.has(r'if not|will|would|planned|expected|projected|scheduled')):
        return True
    if q.has(r'if not|if (?:it|that) was (?:cancelled|delayed)') and (d.has(POSITIVE) or completed(q,k,parts)):
        return True
    if req == {'status'}:
        return True
    named = caps(raw)-q.keys
    if 'who' in req:
        named.update(stem(w) for w in re.findall(r'(?:^|[.!?] )([A-Z][a-z]+) (?:has|is|will|[a-z]+ed|did|took|gave|wrote|handles|runs|went)\b',raw) if stem(w.lower()) not in IGNORED|DATE|ACTION)
    if d.has(GENERIC) and not negative and not unknown and not named and not d.days and not d.nums:
        return False
    if not unknown and not any(related(q,t,k) for t in parts):
        return False
    if not q.has(r'if not') and k not in PREP and 'when' in req and d.has(UNRELATED) and not q.has(UNRELATED) and not unknown:
        if not any(evidence(t,k) and state(t,k) for t in parts) and not d.has(r'after|before|once|until|as soon as|not yet'):
            return False
    if 'when' in req:
        timed = d.days - {'may'} or d.has(TIME) or 'may' in d.days and (d.nums or d.has(r'in may|for may|on may'))
        if q.has(r'when did|when was|what (?:day|date|time) did'):
            timed = d.days or d.has(r'on the \d+|at \d+|ago|just now|last night|earlier|recently|noon')
        if timed and not d.days and not q.has(r'when (?:will|can|does)|time') and not d.has(r'at \d+|ago|just now|immediately'):
            timed = False
        if not timed and not (unknown and not d.quiet and d.has(r'date|time|day|schedule|eta|deadline|timeline|when|how soon|month|week|target|decided|set|scheduled|fixed|unsure|known|settled|confirmed|decide|unclear')) and not (negative and q.has(r'when did|when was|what (?:time|day|date) did|when has')):
            return False
    if 'number' in req and not (d.nums or unknown and d.has(r'number|count|capacity|total|how many|size') or d.has(r'(?:one|zero|none|nobody|no one|couple|few|several|dozen|hundred|thousand|unlimited|all|everyone|half|thirty|forty|fifty|sixty|seventy|eighty|ninety|double|twice|triple)')):
        return False
    if 'who' in req and not (named or d.has(ROLE) or unknown or d.has(r'(?:i|we) (?:did|approved|handled|scheduled|decided|sent|made|published)|no one|nobody|nobody has')):
        return False
    if 'audience' in req and not (d.has(AUD) or d.scope or named or unknown or d.has(r'only|nobody|no one|just us|none|nobody yet')):
        return False
    if 'where' in req and not (has(PLACE, ' '.join(w for w in d.w if w not in q.w or w in ('in','at','the','our','on','by','to'))) or d.has(r'upstairs|downstairs|inside|outdoors|attic|basement|on top|across from|at home') or named or unknown and not d.quiet or d.has(r'nowhere|no location|at \d+')):
        return False
    if 'why' in req and not (unknown or d.has(CAUSE+'|'+SEMANTIC+r'|on hold for|so (?:we|that|you)|for (?:a|the|our|more|better|another|extra)|to (?:avoid|allow|help|improve|prevent|give|make|fix|ensure|keep|accommodate|meet|include|support|handle|let|reduce)|needed|waiting|awaiting|blocked|requested|failed|ran out|timed out|already booked|reserved|could not|concerns?|after')):
        return False
    if 'how' in req and not (unknown or d.has(r'by|via|through|from|using|post|mail\w*|email\w*|click|visit|open|contact|send|email|go to|choose|select|use|follow|call|steps?|automatically|manually|submit|ask|need|just|log\w*|sign\w*|link|then|tap|dashboard|instructions?|fill|press|enter|nothing|no action|do not|cannot|can not|not possible')):
        return False
    if 'what' in req and not (unknown or d.focus - q.keys or d.nums or d.has(r'nothing|none|no changes?')):
        return False
    return True


# Factual support: compare values, commitment, scope and polarity on the
# evidence for the particular event, then check for added claims.
TENTATIVE = r'expected|conditional|depends|probably|likely|if|tentative\w*|propos\w*|possible|possibility|may(?! \d)|might|could|consider\w*|not (?:firm|final|fixed|guaranteed|promised|confirmed|yet (?:final|fixed|confirmed))|no (?:firm|final|fixed|guaranteed|confirmed)|not (?:a )?(?:promise|commitment)|hope\w*|aim\w*|roughly|project\w*|potential\w*|discuss\w*|candidate|estimate\w*|pencil\w*|unconfirmed|not set|target\w*|earliest|suggest\w*|aspiration\w*|optimistic|forecast\w*|subject to|still deciding|not committed|no commitment|undecided|unlikely|as early as|under review'
FIRM = r'confirmed|definit\w*|final\w*|locked|official\w*|guarantee\w*|fixed|certain\w*|firm|set in stone|commit\w*|promise\w*|sure|decided|settled|agreed|scheduled|set (?:to|on|for)|booked|chosen|signed off|approved|reserved|will|going to|must|deadline|no later than|at the latest'
ADD = r'also|as well|in addition|plus|including|even|because|due to|thanks to|caused|reason|led to|requires?|means|so (?:it|we|they|you)|automatically|as a result'
QUALIFIERS = (
    (r'permanent\w*|forever|for good', r'permanent\w*|forever|for good|indefinite\w*'),
    (r'automatic\w*|by default|no action|without (?:any |a )?request|nothing .* (?:need|do)|do not need',r'automatic\w*|default|no (?:\w+ )?(?:action|request|steps?)|nothing|already|without|do not need'),
    (r'free|no (?:extra )?(?:charge|cost|fee)|at no cost',r'free|no (?:extra )?(?:charge|cost|fee)|at no cost|complimentary|waive\w*'),
    (r'without (?:any )?(?:issues?|problems?|errors?|interruption|downtime|delays?)|no (?:issues?|problems?|errors?|interruption|downtime|delays?)|flawless\w*|went smoothly',r'without|no (?:\w+ )?(?:issues?|problems?|errors?|interruption|downtime|delays?)|flawless\w*|smooth\w*|uninterrupted|error free'),
    (r'earlier than planned|ahead of schedule|on time|on schedule|as scheduled',r'early|ahead|on time|on schedule|as scheduled|as planned|expected'),
)
BOILER = words("""able little available remain state shortly entire likely pending underway aware case appreciate patience
hard diligently continue working manage handle additional certain surely roughly expect best moment point
go wait final start general effective confirmed announce planned announcement set official definite appear
requested remind add everything come became step beyond support seem nothing nobody impossible unable
care publicly disclose reveal publish mention identify against original request fact anyone absolutely appearance
take maybe proceed use gain gave forward track live throughout promptly across receive hi
hey hello fine going become end happening scheduled organized determine selected target firm welcome
upcoming continued behalf happens""")
NEW_FACT = r'caused|because|led to|due to|requires?|must|need to|have to|announced|emailed|notified|shipped|sent|called|contacted|delivered|approved|passed|tested|merged|agreed|decided|free|automatically|including|contains?|adds?|includes?|offers?|comes with|along with|despite|affects?|only|by default|as a result|covers?|launched|released|published|enabled|deployed|started|finished|completed|changed|activated|moved|opened|closed|fixed|deleted|removed|without'
EXPLICIT = r'live|went|done|happened|completed|shipped|available|released|delivered|deployed|launched|opened|closed|sent|moved|migrated|enabled|rolled|added|approved|published|implemented|fully|finished|switched|activated|in production|fixed|resolved|posted|online|accessible|already|occurred|uploaded|started|began|changed|removed|notified|made|passed|merged|updated|installed|replaced|turned|renamed|disabled|confirmed|set|built|booked|decided|selected'
LABEL = r'\b(?:public|private|confidential|internal(?: only)?|external|safe to share|approved for sharing|shareable|not for publication|for internal use only)(?: notes?| information| facts?| details?| part| context| update| record| reply)?\s*[:\]]'


def positive_evidence(t,k):
    ev = evidence(t,k)
    direct = [a for _,a in ev if a]
    if direct:
        return 2 if 2 in direct else min(direct)
    if t.has(IMPOSSIBLE) and (ev or t.has(r'^(?:it|that|this|we|the change|they|no)\b')):
        return -2
    if ev and t.has(PROPOSED) or t.has(r'^(?:it|that|this|they|the change|we) (?:is|are|will|should|might|could|may)') and t.has(PROPOSED):
        return -1
    if k in AVAIL and (t.has(CAPABLE+'|'+PRESENT) or state(t,k)==2):
        return state(t,k)
    if k in ('deliver','notify','begin') and state(t,k)==2:
        return 2
    if k in ('fix','change','move','remove') and t.has(r'now|currently|working again|gone|restored'):
        return state(t,k)
    if t.has(DONE) and (ev or not t.verbs or t.has(r'^it|^this|^that|^the change')):
        return state(t,k)
    return 0


def contradiction(q,k,t,rs,claim):
    # Prefer a matching scope and date to avoid taking a completed trial
    # as evidence for a general release, or a test date as the delivery date.
    facts = [(r,positive_evidence(r,k)) for r in rs]
    yes = [r for r,x in facts if x==2 and not separate(t,r)]
    later = [r for r,x in facts if x<0 and not separate(t,r)]
    if k in AVAIL:
        if not t.has(UNRELATED):
            yes = [r for r in yes if not r.has(r'invitations?|notes?|announcement|proposal|guide|draft') or r.has(r'live|available|enabled|deployed|rolled out|in production')]
        if q.has(r'usable|use|operating|functional') and not t.has(r'installed'):
            yes = [r for r in yes if not separate(q,r)]
            later.extend(r for r in rs if r.has('disabled|turned off|offline|out of service'))
    if k=='fix' and any(r.has(r'still') and r.has(SEMANTIC+r'|failures|errors|problems') for r in rs):
        later.extend(rs)
    if not yes and any(r.has(r'not (?:begun|started)|yet to start') or k=='begin' and r.has(NEG) for r in rs):
        later.extend(rs)
    if t.has(r'both') and (any(r.has(IMPOSSIBLE) for r in later) or any(r.has(r'only|not|still') for r in rs)):
        return True
    if claim==2 and any(r.has(UNSET) and evidence(r,k) for r in rs) and not yes:
        return True
    if claim==2 and not t.has(LIMITED) and any(r.has(r'not (?:in|for|on|at|to)') and r.focus&t.focus for r in rs):
        return True
    if k in AVAIL and t.has('regular|public|production') and any(a.has('staging|sandbox') for a in yes):
        if not any(a.has('live|public|production|all') for a in yes):
            return claim==2
    if claim==2 and yes and later and any(r.focus&t.focus for r in later) and not any(r.focus&t.focus for r in yes):
        return True
    if q.has(r'beta|pilot|tester\w*') and yes:
        later = [r for r in later if not r.has(GENERAL) or r.has(LIMITED)]
    if k in AVAIL | words('change move fix merge'):
        if not wrong_scope(q,t):
            narrow = [r for r in yes if wrong_scope(q,r) and not r.focus&t.focus]
            yes = [r for r in yes if r not in narrow]
            later.extend(narrow)
        if t.has(GENERAL) and not t.has(LIMITED):
            yes = [r for r in yes if not r.has(LIMITED) or r.has(GENERAL)]
    if claim==2:
        if not yes and later:
            return True
        if yes and t.days-{'may'}:
            if any(r.days-INTERVAL for r in yes) and not any(t.days & r.days for r in rs if positive_evidence(r,k)>=0 and (r in yes or r.focus&t.focus)):
                return True
        if k!='finish' and not yes and t.has(EXPLICIT) and not any(r.has('postponed|rescheduled|never') for r in rs) and not any(x.verbs and evidence(x,k) for x in rs):
            if k in ('test','approve','merge','review','notify','decide','book','cancel'):
                return True
            if not any(r.has(EXPLICIT+'|'+DONE+'|'+CAPABLE) and (r.focus&t.focus or not t.focus) and not r.has(UNRELATED+'|'+FUTURE+'|'+NEG) for r in rs):
                return True
        if not yes and not later and k in AVAIL:
            if any(r.has(UNRELATED+'|'+PROPOSED+'|'+IMPOSSIBLE) for r in rs) and not any(r.has(PRESENT+'|'+CAPABLE) and not r.has(IMPOSSIBLE) for r in rs):
                return True
    if claim < 0 and yes and not later and not t.open and not any(a.has(r'not|no|until|still|must wait|pending|awaiting') for a in rs):
        if claim == -2 or t.has(r'will|expected|plan\w*|scheduled|going to|target\w*|tomorrow|upcoming|not yet|next'):
            return True
    if claim == -1 and t.days-{'may'} and later and any(r.days for r in later):
        if not any(r.days&t.days for r in later):
            return True
    return False


def supported(rs0,q,k,d,parts,answer):
    r = Span(re.sub(LABEL,' ',rs0))
    rs = spans(re.sub(LABEL,' ',rs0)) or [r]
    if d.nums - r.nums and not (r.has(r'only \w+ and \w+') and d.nums=={'2'}) or d.days - r.days - INTERVAL - {'may'}:
        return False
    if any(z and z not in r.s and z not in q.s for z in quoted(answer)):
        return False
    for when in re.findall(r'\bto ((?:[a-z]{3,9} )?\d+|[a-z]+day)\b',d.s):
        if re.search(r'\bfrom '+when+r'\b',r.s) or r.has(r'to \w+day') and when.endswith('day') and 'to '+when not in r.s:
            return False
    invented = caps(answer) - r.keys - q.keys - BOILER - ACTION
    if invented and (not d.quiet or invented & (d.content - TOPIC)):
        return False
    top = r.keys | q.keys | BOILER | TOPIC | ACTION | DATE
    if d.has(r'everyone|everybody|all|every|anyone|entire|full|fully|everywhere|globally') and not d.has(r'not (?:all|every|any|everyone)|no|never|not yet'):
        if not r.has(GENERAL+r'|available to|open to|without restriction|customers?|users?|members?') or r.has(LIMITED) and not r.has(GENERAL):
            return False
    if d.has('only|exclusively|restricted to|limited to') and not r.has(LIMITED+'|exclusive|except|no|not|existing|still|alone|restricted|closed|none|first') and not d.quiet and not d.has(r'not only|not just'):
        return False
    if d.has(r'next|last|by the end') and d.days & INTERVAL and not r.has(r'next|last|this|by the end|after|before|week|month|year|quarter|tomorrow|yesterday'):
        return False
    for p,accept in QUALIFIERS:
        if d.has(p) and not r.has(accept):
            return False
    for t in parts:
        if not t.w:
            continue
        if t.quiet and not t.has(EXPLICIT) or t.has(GENERIC+'|doing everything') and not t.has(NEW_FACT) and not t.days:
            continue
        if t.open and not t.quiet and not r.open and not r.has(TENTATIVE+r'|pending|not|no|awaiting|unavailable|in discussion|still (?:waiting|deciding)'):
            if r.days or r.has(FIRM):
                return False
        if t.has(FIRM) and (t.days or t.has('will|scheduled|promised|guaranteed|definitely|set for|firm date')) and not has(TENTATIVE+'|'+NEG+'|'+UNSET,t.s.removeprefix('no ')):
            same = [a for a in rs if a.days&t.days] or [r]
            if any(a.has(TENTATIVE) for a in same) and not t.has(r'meet|meeting') and not any(a.has(FIRM) and not a.has(TENTATIVE+'|'+NEG) for a in same):
                return False
            if r.open and not r.has(r'scheduled|planned for|approved|forecast|target\w*|will|set for') and not r.days:
                return False
        if t.days:
            if (t.has('next') and r.has('last') or t.has('last') and r.has('next')) and not (r.has('next') and r.has('last')):
                return False
        if t.has('not yet|never|no|nothing|nobody') and not (r.has(NEG+'|'+FUTURE+'|'+LIMITED+'|'+UNSET+'|still|disabled|failure|waiting|testing|after') or t.quiet):
            return False
        if t.scope-r.scope-q.scope-{'everyone','public','production','client','staff','visitor','family'} and not t.has(NEG):
            return False
        claim = positive_evidence(t,k)
        if not claim and t.has(POSITIVE) and not q.has(r'will|would|scheduled|plan\w*|could|might'):
            claim = 2
        if not claim and t.has(NEGATIVE):
            claim = -2
        if claim and not (t.quiet or t.open) and contradiction(q,k,t,rs,claim):
            return False
        for i,x in t.verbs:
            if matches(k,x) or x in ('begin','finish','access','plan','open','build') or not finite(t.w[i]):
                continue
            if aspect(t,i,x)==2 and contradiction(q,x,t,rs,2):
                return False
        novel = t.content - top - t.nums - SCOPE
        if len(novel)>=3 or len(novel)>=2 and (t.has(NEW_FACT+r'|beside|next to|instead|at|in') or len(t.content&r.content)<=1):
            return False
        if novel and t.has(ADD) and not (t.has(NEG) or t.quiet) and not r.has(CAUSE+'|'+ADD+r'|after|before|so|because|since|for|following') and not t.has(r'also|as well|plus'):
            return False
        if t.has(r'because|due to|caused by|reason (?:is|was)|owing to') and not t.quiet and not t.has(NEG):
            if r.has('because|due to|caused by') and not any(a.has('because|due to|caused by') and t.focus&a.focus for a in rs):
                return False
        if novel and not t.has(NEG) and (t.has(r'includ\w*|contain\w*|plus|comes with|as well as|affects?|added|support\w*|need to|requires?|will (?:also )?(?:notify|send|contact|receive)|along with|caused by') or not (t.content&r.content) and not t.has(NEG+'|'+FUTURE+'|'+POSITIVE)):
            return False
    return True


def classify(record,question,draft):
    q = Span(normalize(question))
    k = target(q)
    d = Span(normalize(draft))
    parts = spans(d.s)
    labels = (supported(normalize(record),q,k,d,parts,draft),
              responsive(q,k,d,parts,draft), disclosed(record,q,d),
              completed(q,k,parts))
    return ''.join('1' if v else '0' for v in labels)
