"""Standalone rule-based classifier for the twenty application questions."""
import re


class Line(str):
    """Word-start patterns, allowing stems. Use an explicit end boundary if needed."""

    def __call__(self, pattern):
        return re.search(r"\b(?:" + pattern + ")", self) is not None

    def omit(self, pattern):
        return Line(re.sub(r"\b(?:" + pattern + ")", " ", self))

    def numbers(self):
        return Line(re.sub(_NUM_WORDS, lambda m: _NUM[m[0]], self))._combine()

    def _combine(self):
        t = re.sub(r"\b(a|\d+) hundred(?: and)?(?: (\d{1,2})\b)?",
                   lambda m: str((1 if m[1] == 'a' else int(m[1])) * 100 + int(m[2] or 0)), self)
        t = re.sub(r"\b(\d*[2-9]0) ([1-9])\b", lambda m: str(int(m[1]) + int(m[2])), t)
        t = re.sub(r"\b(\d+)(?: (inches|hours?)?)? ?(?:and )?(?:a |1 )?(quarter|half)\b",
                   lambda m: m[1] + ('.5' if m[3] == 'half' else '.25') +
                   (' ' + m[2] if m[2] else ''), t)
        t = re.sub(r"\b(\d+) (1/2|1/4|3/4)\b",
                   lambda m: m[1] + {'1/2':'.5','1/4':'.25','3/4':'.75'}[m[2]], t)
        return Line(re.sub(r"\b(?:a |an )?(half|quarter)(?: of)? (?:an? )?(?=hour|inch)",
                           lambda m: '0.5 ' if m[1] == 'half' else '0.25 ', t))


_UNITS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
          "fourteen fifteen sixteen seventeen eighteen nineteen").split()
_NUM = {word: str(n) for n, word in enumerate(_UNITS)}
_NUM.update({word: str(n * 10) for n, word in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)})


_NUM_WORDS = re.compile(r"\b(?:" + "|".join(_NUM) + r")\b")


def _sales(s):
    direct = s(r"from you\b|(?:at|through|in|on|via|off|using) your\b|"
               r"your (?:own |main |online |web |local )?(?:shop|site|store|counter|"
               r"web|order|checkout|stall|market|booth|branch|till|kiosk|mail|parcel|team)|"
               r"direct(?:ly)?\b|you (?:sent|shipped|sold|delivered|mailed|supplied)|"
               r"paid you|my order (?:with you|#)|yourself")
    declined = s(r"refund|money back|credit (?:only|instead)|reimburs|can live with|"
                 r"do not (?:need|want|send|replace|ship|bother)|no (?:need|more|new|replacement|exchange|thanks)|"
                 r"just (?:report|flag|let you know|a heads up)|keep(?:ing)? (?:this|it|them|the)|"
                 r"(?:already|have|has|was|you) (?:been )?(?:replaced|resolved|sorted|refunded|fixed)|"
                 r"thank\w* for (?:the )?(?:replacement|second|new)|problem (?:solved|gone)|all sorted")
    provided = s(r"here(?:'s| is| are) (?:a |the |my |some )?(?:photo|image|pic|scan)|see (?:the |my )?(?:photo|pic|image) (?:below|here|enclosed)|attach(?:ed|ing|ment)|enclosed|included (?:a |the |my )?(?:photo|pic|image|scan)|"
                 r"(?:photo|pic|image|scan|snapshot|picture|video)\w* (?:is |are |was |were |already )?"
                 r"(?:here|below|sent|included|on file|uploaded|in (?:my|the|this|your))|"
                 r"(?:already |just |i |i've |we |we've )(?:sent|emailed|uploaded|shared|forwarded|posted)"
                 r"[^.]{0,38}(?:pic|image|photo|scan|shot|video)|you (?:have|got|saw|can see).{0,25}(?:pic|image|photo)")
    visible = s(r"damag|broken|broke\b|crack|crush|dent|warp|tear|tore|torn|gouge|mark(?:s|ed)?\b|scratch|"
                r"bend|bent|split|chip|crumpl|squash|wrinkl|fold|creas|stain|smear|smudg|"
                r"blot|splatter|streak|faded|faint|blur|fuzz|bleed|off cent|uneven|upside|backward|"
                r"mis(?:print|align|cut|spell|bound|sing (?:ink|print|text|line|letter|page|corner|strip))|"
                r"crook|lopsid|slant|skew|tilt|doubled|overlap|twice|strip\w* of ink|"
                r"(?:ink|text|print|design|heading|letter|image|word|page|line|logo).{0,30}"
                r"(?:missing|cut off|off the|blank|diagon|repeat|shift|out of|other side|gap|pale)|"
                r"blank (?:strip|patch|page|space)|peel|curl|bubble|leak|wet\b|soak|"
                r"ripped|snapp|fell (?:out|off|apart)|falling|detach|loose|coming (?:out|off|apart|away)|"
                r"come (?:off|apart|away|undone|unstuck)|came (?:off|apart|away|undone|unstuck)|hole\b|"
                r"fray|shatter|dinged|scuff|discolor|rubb?ed off|binding|stitch|spine|glue (?:show|stain)")
    return direct and not declined, visible and not provided


def _bugs(s):
    old = s(r"old(?:er)?\b|previous|earlier|legacy|prior|last (?:build|release|version)|"
            r"version \w+|v\d|from \d|upgrad|updat|migrat|convert|carried|upgrade wizard")
    carried = s(r"import|migrat|conver[st]|transfer|carri|carry|inherit|retain|preserv|"
                r"kept|keep|brought|bringing|copied|copying|saved (?:in|by|with|from|on|under|before)|"
                r"creat\w* (?:in|by|with|from|on|under|before)|made (?:in|by|with|on|before)|"
                r"exported from|left (?:over|intact)|intact|reus|restore|in place|over the (?:old|top)|"
                r"(?:old|legacy|previous|earlier|existing|pre update|pre upgrade|upgraded|"
                r"version \w+|v\d+)(?: build's| release's)? "
                r"(?:app |local )?(?:project|setting|pref|document|profile|account|workspace|data|file|"
                r"config|backup|folder|layout|template|board|shortcut|database|cache|library|format|notebook)|"
                r"(?:profile|pref\w*|document|file|setting|template|data|project|database|workspace)\w* (?:from|through|survived|across)")
    upgrade = old and carried and not s(r"did not (?:import|keep|migrate)|without (?:keeping|importing|bringing)|nothing (?:was )?carried")
    unclear = s(r"no (?:idea|clue|pattern|details|steps)|sometimes|occasionally|every (?:so often|now and then)|"
                r"(?:feels?|look\w*|act\w*|seems?|behav\w*) (?:a (?:bit|little) )?(?:odd|weird|funny|off|wrong|strange|different|slow|sluggish|unstable|buggy)|"
                r"something|not sure|do not know|cannot (?:recall|remember|say|tell|pin|put|repeat|reproduce|narrow)|"
                r"wish i knew|try to pin|random|unpredict|at some point|no way to|forgot|forget|"
                r"i think|not certain|somehow|myster|wonky|glitchy|messy|flaky|quirky|fussy|off somehow|"
                r"from time to time|once in a while|not (?:remember|recall|sure)|lost track")
    trigger = s(r"when|whenever|after|while|on (?:a |the )?(?:new|fresh|blank|empty|start|launch|opening)|"
                r"with |tap|click|select|choos|hit |open|press|drag|drop|save|load|create|paste|type |typing|"
                r"insert|export|import|print|convert|run |go to|toggle|start|launch|resize|switch|close|"
                r"trying|try |scroll|copy|rename|delet|undo|double|move |set |turn |edit|add |enter|"
                r"reorder|pick |use |using |change|reproduc|repeat|every time|always|each time|step")
    return trigger and not unclear, upgrade


_DAYS = r"(?:mon|tues|wednes|thurs|fri|satur|sun)days?"
_MONTHS = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"


def _bulletin(s):
    sourced = s(r"according to|per (?:our |the |a |[a-z]+'s )|(?:figures?|numbers?|statistics?|data|count|reports?|survey) from|"
                r"(?:staff|organizer|official|committee|association|group|club|board|council|librarian|school|library|hall|"
                r"office|manager|team|leader|director|coordinator|chair|records?|registers?|books?|tallies|report|survey|"
                r"tally|log|counter|ledger|poll|study|organiser)\w* (?:has |have )?(?:say|said|note|estimate|"
                r"report|found|show|count|record|list|claim|put|wrote|confirm|reveal|find|give|suggest|track|indicate)|"
                r"based on|as (?:reported|counted|recorded)|we (?:counted|surveyed|recorded)|the \w+ (?:counted|reported)")
    quote = s(r"anonymous|unattributed|unnamed|unidentified|unsigned|without (?:a |any )?(?:name|signature|credit|source)|no (?:name|credit|source)|"
              r"somebody (?:said|wrote)|someone (?:said|wrote)|a (?:voice|passerby|visitor|commenter) (?:said|wrote)")
    for q in re.findall(r'"([^"]+)"', s):
        speech = bool(re.search(r"\b(?:i|i'm|we|our|you|me|my|us|it's|this|that's|they|your|could|would|is|was|never|love|best)\b|[,!?]$", q))
        if speech and not s(r"called|titled|named|film|movie|concert|screening|play |show |novel|book |exhibit|cinema|mural|performance|song |workshop |"
                            r"said|says|wrote|told|explains?|promis|add(?:s|ed)|remark|recall|ask|announc|according to|notes?|quoted"):
            quote = True
    a = s.numbers()
    stats = '%' in a or a(r"percent|doubl|tripl|quadrupl|grew|growth|increase|rose by|climb|soared|jumped|"
                          r"(?:fell|drop\w*|up|down|risen|gained|grown|shrank|declin\w*) (?:by )?(?:\d|a (?:third|half|quarter))|"
                          r"(?:a |one )?(?:quarter|third|tenth) of|\d+ (?:out of|in|of (?:every|the) \d|times|quarter|fifth|third|tenth)|half (?:of |the )|"
                          r"(?:most|majority of|nearly all) (?:the |of )?(?:residents|neighbors|locals|visitors|people|families)|"
                          r"(?:attendance|turnout|crowd|audience|visits?|membership(?! includes| costs)|visitors?|traffic|sales|total|count|"
                          r"welcomed|attracted|served|sold|drew|raised|collected|recorded|signed up|fed|doubled|draws)"
                          r"[^.]{0,28}\d+|"
                          r"\d+ (?:more |fewer |new |local |different |regular |extra |additional )?(?:visitors?|residents?|"
                          r"families|people|neighbors?|locals|attend|children|kids|fans|volunteers?|cyclists?|participants?|"
                          r"customers?|signatures?|members?|riders?|tickets?|households?|readers?|guests?|users?|turned up|came |showed up|joined|votes?)")
    timing = Line(re.sub(r'"[^"]+"', ' ', s)) if s(r"title|book|mural|song|film|movie|screening|cinema|show |exhibit|call(?:s|ed)") else s
    dated = timing.omit(fr"(?:{_DAYS}\b,? (?:the )?)?(?:{_MONTHS}\.? \d{{1,2}}(?:st|nd|rd|th)?|"
                   fr"\d{{1,2}}(?:st|nd|rd|th)? (?:of )?{_MONTHS}|(?:\d{{4}}[-/])?\d{{1,2}}[-/]\d{{1,2}})"
                   fr"(?:,? (?:a |on )?{_DAYS})?")
    dated = dated.omit(fr"(?:every|any|regular|each|all|last|weekly|most|past|on alternate|every other|"
                       fr"first|second|third|fourth) (?:\w+ )?{_DAYS}\b|{_DAYS}s\b")
    vague = dated(fr"today|tonight|tomorrow|yesterday|soon|this (?:coming )?(?:week|month|year|morning|afternoon|evening|spring|summer|autumn|fall|winter)|"
                  fr"(?:next|coming|later this|early|late|mid|sometime|some time|around|toward the end of|before|after|"
                  fr"beginning of|start of|end of|in|through|by|during) (?:the |in |of |next |a )?"
                  fr"(?:{_MONTHS}\b|week|month|year|spring|summer|winter|fall|autumn)|"
                  fr"{_DAYS}\b|weekend|in (?:a |\w+ )?(?:few |couple of )?(?:days|weeks|months)|"
                  fr"later in|date (?:to|pending)|to be announced|coming up|sometime|shortly")
    return quote or (stats and not sourced), vague


def _meeting(s):
    t = s.numbers()
    invalid = t(r"cancell?ed|expired|released|lost (?:the|our)|dead\b|no longer works|fell through|broken|invalid|does not work")
    booked = not invalid and t(r"(?:room|space|suite|meeting area|studio|reservation|venue)[^.]{0,34}"
                               r"(?:booked|held|saved|reserved|taken care of|secured|sorted|covered|confirmed|in place)|"
                               r"(?:booked|held|holding|reserved|secured|got|have|saved|gotten|keeping|arranged) "
                               r"(?:us |the |a |our |an |small |large |big |meeting |conference |studio |side |usual |review ){1,5}(?:room|space|suite)|"
                               r"standing (?:booking|room|reservation)")
    outdoors = t(r"patio|outside|outdoor|terrace|courtyard|park\b|garden|roof|picnic|lawn|porch|deck|"
                 r"at (?:their|the client's|her|his) (?:office|place|studio)|moved (?:out of|from) (?:our |the )?studio")
    # Only count people co-located in the studio. A host can be implicit.
    onsite = r"(?:studio|in person|on site|onsite|here\b|our office|in the office|in house)"
    group = False
    for m in re.finditer(r"\b(?:\d+|both|pair|couple|dozen|everyone|whole (?:team|group)|all of us)\b", t):
        before = Line(t[max(0,m.start()-54):m.start()])
        after = Line(t[m.end():m.end()+70])
        before = Line(re.split(r"[.;,]|\b(?:and|but|plus)\b", before)[-1])
        first = Line(re.split(r"[.;,]|\b(?:but|plus|while|with \d+|and \d+)\b", after)[0])
        if not (first(onsite) or before(onsite) or (t(onsite) and not first(r"online|home|phone|remote|call|video|elsewhere|offsite|away|dial|train|laptop|watch|on camera"))):
            continue
        if Line(first.lstrip())(r"^(?:online|remote)") or (first(r"online|remote|home|offsite") and not first(onsite)):
            continue
        n = int(m[0]) if m[0].isdigit() else (2 if m[0] in ('both','pair','couple') else 3)
        other = (first(r"join(?:ing)? me|(?:with|and|plus) (?:i\b|me\b|myself|the |our |a |another|my )|meet(?:ing)? me") or
                 before(r"(?:i|me|myself|the \w+|our \w+|my \w+) (?:and|plus|with|along with|joined by)\s*$") or
                 bool(re.search(r"\b(?:i|me|myself|the \w+|our \w+|my \w+) (?:and|plus|with|along with|joined by) $", t[:m.start()])))
        if n + int(other) >= 3:
            group = True
    if t(onsite) and (t(r"the \w+, (?:the )?\w+,? and|i(?:'ll| will)? (?:host|join|meet|be with) (?:2|both)|"
                          r"(?:2|both) (?:\w+ )?(?:plus|along with) (?:me|i|the |another |a )|trio|3 of us") or
                       t(r"(?:3|4|5|6|7|8|9|10) (?:of us )?(?:will )?(?:meet|gather|sit|be )[^.]{0,15}studio")):
        group = True
    if t(r"(?:down to|only|just|leaves?|now) (?:the )?(?:2|1|a pair|me and)|"
         r"(?:2|1) (?:of us )?(?:left|remaining|in person|here|at the studio|on site)|"
         r"(?:no one|nobody) (?:at|in|will|is)|all remote|entirely (?:online|remote)"):
        group = False
    link = not invalid and t(r"(?:link|url|video call|video invite|meeting code)[^.]{0,36}(?:works|valid|sent|set up|in (?:the|our)|ready|already|booked|active|available|circulated)|"
                             r"(?:standing|same|existing|usual|original|permanent|regular|already|has|have|sent|reuse|share|using|use|provided|suppl\w*|got)"
                             r"[^.]{0,24}(?:link|url|meeting code|video room)")
    remote = t(r"remote|online|off ?site|on camera|video|by zoom|live\b|stream|from home|virtually|virtual |"
               r"(?:join|attend|call|watch|connect|dial|present|participate|listen|follow|sit in|share)\w*[^.]{0,32}"
               r"(?:from |screen|laptop|tablet|internet|web|computer|overseas|elsewhere|another city)|"
               r"(?:over|via|on|by) (?:the |a )?(?:screen|laptop|tablet|zoom|computer|web)")
    tentative = t(r"wants? to|would like to|hop(?:ing|es?) to|might|could |maybe|possibly|not (?:confirmed|sure|joining)|"
                  r"if (?:she|he|they)|no (?:one|1)\b|nobody (?:will|is)|no (?:live|video|remote|one)|has not|not coming|backed out|will not (?:join|be)|"
                  r"recording|watch (?:it )?later|notes later|phone (?:call|only)|by (?:regular )?phone|audio only|voice only|"
                  r"(?:ordinary|regular|normal) (?:telephone|phone)|no computers|landline")
    return group and not booked and not outdoors, remote and not link and not tentative


def _field(s):
    staged = s(r"interview|rehears|music|concert|perform|synth|fake|studio|foley|imitat|recreat|staged|"
               r"i (?:asked|made|told|had|shook|arranged|played)|we (?:asked|made|told|had|played)|"
               r"(?:got|asked|told|invited|persuaded|instructed) (?:them|the|my|us|someone|a|everyone)|"
               r"on (?:my |a )?(?:cue|command|purpose|request)|for (?:the |an? )?(?:effect|mic|intro|show|recording)|"
               r"library|stock |archive|download|licensed|bought|sent (?:me|us|over)|friend's|someone else|"
               r"(?:friend|colleague|producer|neighbor|team|crew|partner) (?:recorded|sent|taped|caught|captured)|"
               r"(?:speech|talk|reading|lecture|poem|dialogue|narration|conversation)\b")
    ended = s(r"silence|silent|(?:long|natural|clean|full|quiet) (?:pause|gap)|pause (?:at|before)|quiet (?:pause|gap|tail|before|at|by|after|end|last|bit|second|room)|"
              r"(?:ends?|finishes?|closes?) (?:in |with |on )?(?:a |the )?(?:quiet|pause)|"
              r"goes quiet|went quiet|died|dies|dying away before|faded|fade out|fades away|"
              r"tail(?:ed|s)? (?:off|away)|eased|vanish|gone (?:by|before|when)|decay\w* (?:away|fully|completely|before)|"
              r"(?:stop|quit|end|finish|trail|die|drop|die|cut)\w* (?:well |long |just |away |naturally )?before|"
              r"natural (?:end|stop|break|pause)|settle[sd]? (?:down|before)|nothing (?:at|left|audible)|"
              r"no (?:noise|sound)|(?:intentional|deliberate|hard|sharp|clean|abrupt) (?:cut|stop|end)|"
              r"on purpose|deliberately|intentionally|(?:want|need|keep|leave|meant|supposed|must)[^.]{0,48}(?:dead|hard|abrupt|sudden|sharp|snap|cut|stop|chop)")
    ongoing = s(r"still (?:hear|audible|there|going|running|playing|buzzing|ringing|at |sound|hang|hanging|strong)|"
                r"through (?:the )?(?:cut|edit|end)|across (?:the )?(?:cut|edit)|"
                r"(?:another|but|though)[^.]{0,38}(?:to the end|at the (?:cut|end)|right up|continues|still)")
    return not staged, not ended or (ongoing and s(r"but|though|except|however"))


def _garden(s):
    t = s.omit(r"(?:no|without|not a|not any|have not seen any|still no) (?:sign of )?(?:any )?(?:new |fresh )?(?:\w+ )?(?:shoot|leaf|leaves|bud|growth|flower|stem|root|sprout|frond|growth)\w*")
    growth = t(r"(?:new|fresh|first|another|extra|brand new|more) (?:\w+ ){0,3}"
               r"(?:leaf|leaves|bud|shoot|stem|flower|root|frond|sprout|growth|twig|branch|tip|bloom|tendril|runner|seedling|offshoot)|"
               r"(?:flower|blossom|bud|bloom|leaf|leaves|frond|petal)\w* [^.]{0,28}(?:open|unfold|unfurl|appear|showed|burst|emerg|sprout|popped|bloom)|"
               r"(?:root|shoot|bud|sprout|leaf|leaves|frond|stem)\w* [^.]{0,24}(?:appear|poke|popped|came|come|peeking|breaking|through|sticking out|showing|emerg)|"
               r"grew|grown|growing|elongat|lengthened|sprouted|bloomed|flowered|blooming|unfurled|"
               r"(?:centimet\w*|inches|inch|mm|cm|finger|notch|mark|tip)[^.]{0,24}(?:now|more|past|above|below|beyond|taller|longer|higher)|"
               r"(?:longer|taller|higher|length|height|past|above|beyond|reached|added|gained|extended|put on) .{0,24}(?:yesterday|inch|mark|centimet|cm|mm|line|last week)")
    fake = t(r"turned out|false alarm|mistook|actually (?:an? )?(?:old|the same)|looked like|not (?:really |actually )?(?:new|a new)|"
             r"(?:grew|grown) (?:wider|bigger|broader|fatter)|without (?:a single |any )?new|(?:yet |still )?closed bud|bud [^.]{0,27}(?:fatter|bigger|larger|swollen|swelled)|still closed|has not (?:lengthened|grown|opened)|no change|no new|nothing (?:fresh|new)|no longer than|same (?:height|length)|"
             r"no (?:growth|extra)|unchanged|just (?:an? )?(?:old|the same)|not yet|no taller")
    tilt = s(r"lean|tilt|bend|bent|angl|slope|list(?:s|ing|ed)\b|lopsided|crook|reach|stretch\w* (?:for|to|toward)|"
             r"curv|bow(?:s|ed|ing)\b|swing|swung|tip(?:ped|ping)|turn\w* (?:to|toward|for|itself)|"
             r"(?:all|only|every|most|crowd|bunch|cluster|bare|heav|more|favor|weight|one side|new|fresh)[^.]{0,46}"
             r"(?:side|toward|towards|fac(?:e|ing) the|window|light|along one edge)|"
             r"(?:side|half) [^.]{0,20}(?:bare|empty|full|much|heavier|denser)|toward|one side|lightward|windowward")
    fixed = s(r"glued|built in|bolt|fixed|fasten|anchor|attached|mounted|screwed|immov|nailed|cement|outdoor bed|planted in (?:the )?ground|"
              r"cannot (?:move|turn|rotate|spin)|no way to (?:turn|rotate)|too heavy|"
              r"already (?:spun|rotat|turned|turning|gave)|just (?:spun|turn|rotate)|(?:spun|turned|rotated) [^.]{0,28}(?:today|already|this morning|after|just now)|"
              r"straight (?:again|up|as|now)|upright|not (?:lean|bend|tilt|reach)|no (?:sign of (?:a )?)?(?:lean|tilt|longer)|evenly|balanced|all (?:the way )?(?:around|sides)|both sides|"
              r"crooked shelf|wind\b|weight of|knocked|falling over")
    return growth and not fake, tilt and not fixed


def _books(s):
    t = s.numbers()
    pages = list(re.finditer(r"\b(\d{1,4}) (?:pages?\b|pp\b)", t))
    short = False
    if pages:
        length = int(pages[0][1])
        for m in pages[1:]:
            if Line(t[m.end():m.end()+40].lstrip())(r"^(?:of )?(?:map|note|endnote|footnote|appendi|glossary|intro|preface|foreword|index|afterword|ad|back matter|extra)"):
                continue
            if Line(t[max(0,m.start()-43):m.end()])(r"story|text|actually|cho\w+|read |novel|our |pick|selected|itself"):
                length = int(m[1])
        extras = re.findall(r"\b(\d+) (?:of (?:which |them )?|pages? |are |for |of |separate |is |the |extra |only |just )*"
                            r"(?:maps?|endnotes?|footnotes?|notes?|appendi\w+|glossary|introduction|preface|foreword|"
                            r"index|afterword|ads|back matter|bibliograph\w*|commentary|discussion|photos?|bonus|advertis\w*)\b", t)
        extras.extend(re.findall(r"\b(?:maps?|endnotes?|notes?|index|appendix|intro\w*|foreword|afterword|glossary) (?:of |takes? |covering |runs? to |is |fills? )(\d+) pages?", t))
        if length == int(pages[0][1]) and not t(r"excluding|does not include|plus|in addition|without|not counting|on top of"):
            length -= sum(map(int, extras))
        short = 0 < length <= 180
    else:
        units = re.findall(r"\b(\d+(?:\.\d+)?) (hours?|hrs?|minutes?|mins?)\b", t)
        if units:
            total = sum(float(num) * (60 if unit.startswith('h') else 1) for num, unit in units)
            short = 0 < total <= 240
    incomplete = s(r"sampler|sample of|extract|excerpt|abridg(?:ed|ement|ment)|just (?:one|the first|a )?(?:chapter|part|section)|"
                   r"(?:first|opening|last) (?:\d+ |\w+ )?pages of|fragment|selection from|only part|much longer|preview|unfinished")
    translation = s(r"translat(?:ion|ed|or|ing)|rendered (?:in|into|from|by)|(?:english|our language|local) version of|"
                    r"from the original (?:\w+ )?by|brought into our language")
    not_read = s(r"retell|adapt(?:ed|ation)|inspired by|untranslated|not (?:a |in )?translat|no translation|"
                 r"(?:read|reading|listen|use|using|choos|pick|stick|selected|go with|want|chose|choosing|following)[^.]{0,22}"
                 r"(?:the |in |to |its |only |just |author's )*(?:original|untranslated)|"
                 r"(?:only|just) (?:the )?(?:publisher's |author's )?(?:intro|foreword|preface|notes|title)[^.]{0,30}translat|"
                 r"translation (?:exists|available|is available|is optional|on the side)|"
                 r"translated (?:elsewhere|into (?:several|other|many))|written (?:directly |originally )?in (?:our|english)")
    return short and not incomplete, translation and not not_read


def _lost(s):
    detail = s.omit(r"(?:no|without|nothing|cannot remember (?:any|the)) (?:\w+ )?(?:name|label|detail|mark|sticker|strap|number|initial|writing|pattern|color|colour|inscription)\w*")
    unique = ('"' in detail or detail(r"initials?|engrave|monogram|embroider\w* (?:with|letters|name|initial)|inscri|"
                                       r"(?:my|our|a|the|full|first|last) (?:name|number|address|phone number|signature)|"
                                       r"tagged|serial|signature|lettering|says\b|reads\b|spells\b|labelled|labeled|marked|"
                                       r"written|writing|stitched (?:a|an|the|my)\b|printed (?:on|across)|"
                                       r"(?:contain|inside|holding|filled with|pocket had|pocket has|pocket with)"
                                       r"(?:s|ing)? (?:some |three |two |my |a |an |one |the )?(?!it\b|there\b|the bus\b|the shuttle\b)\w+ (?:and|plus|with)"))
    groups = (
        r"black|red\b|scarlet|crimson|cherry|blue|teal|turquoise|indigo|navy|green|lime\b|olive|white|cream|ivory|"
        r"gr[ae]y|purple|lavender|yellow|orange|pink|brown|tan\b|brown|maroon|beige|violet|gold|silver|coral|"
        r"burgundy|aqua|lilac|yellow|magenta|rust\b|clear\b|transparent|cobalt|bright|neon|dark\b|pale\b|multicolor",
        r"tiny|huge|large|small|big\b|little|mini|oversiz|short\b|long\b|wide|narrow|medium|thin|thick|pocket siz|"
        r"child|kid siz|adult siz|size |travel siz|\d+ (?:inch|cm|ml|lit|oz)|round|square|oval|curved|rectangular|shaped",
        r"metal|steel|plastic|leather|wool|cotton|silk|knit|canvas|wood|rubber|cork|bamboo|straw|denim|alumin|"
        r"glass\b|ceramic|copper|brass|iron\b|velvet|satin|woven|crochet|linen|fabric|nylon|fleece|suede|fur\b|mesh|vinyl",
        r"stripe|check|pattern|plaid|dott|polka|spot|flower|floral|print|paisley|tartan|zigzag|plain\b|star|embroider|"
        r"rainbow|patch|painted|logo|picture|motif|decorat|design|sticker|drawing|badge|pin\b|cartoon|dragon|bird|heart",
        r"broken|chip|scrat|dent|bent|stain|crack|scuff|torn|ripped|split|fray|damag|wear\b|worn|faded|loose|"
        r"(?:missing|lost|without) (?:one|an?|its|the) (?:strap|button|wheel|key|lace|piece|handle|lid|cap|buckle)|"
        r"tear\b|hole\b|taped|repair",
        r"pocket|zipper|button|strap|buckle|handle|pom pom|tassel|fringe|zip\b|trim\b|ribbon|lining|tag\b|charm|"
        r"string|drawstring|hood\b|key ?ring|chain\b|knot\b|loop\b|cord\b|lace|clip\b|tied|attached|beads",
        r"containing|contains|filled with|in (?:the |its )?(?:front )?pocket|(?:card|keys?|wallet|tickets?|notes?|book|money|coin|photo|pen|glasses)\w* inside",
    )
    identifiable = unique or sum(map(detail, groups)) >= 2
    shuttle = s(r"shuttle|festival (?:bus|van|coach|ride|minibus)|event (?:bus|van|coach|minibus)|"
                r"(?:bus|coach|van|minibus) (?:to|from|between|for) (?:the )?(?:festival|fair|venues|grounds|stages)")
    later = s(r"(?:then|afterward|later|after (?:i |we )?(?:got|getting|stepping|leaving)|once (?:i |we )?(?:got|off))[^.]{0,55}"
              r"(?:used|had |held|wore|carri|saw|put |opened|took |wrote|still|was with|remember|paid|set |read |bought)|"
              r"(?:after|since|off) (?:we |i )?(?:left|got off|stepped off|leaving|getting off|the ride|the shuttle)[^.]{0,35}"
              r"(?:had|used|still|wore|saw)|(?:had|held|used|saw|wore|with me)[^.]{0,30}(?:after (?:getting|i got|we got|the ride|the shuttle)|since getting off)|"
              r"never (?:rode|took|boarded|got on|on)|did not (?:ride|take|board|use|get on)|before (?:boarding|getting on|i boarded|i got on)|"
              r"not (?:on )?(?:the )?(?:festival )?(?:shuttle|bus)|(?:at|near|by|outside) (?:the )?(?:festival )?shuttle (?:stop|queue|line)|"
              r"regular (?:city|town|bus)|public (?:bus|transport)")
    later = later or s(r"(?:had|held|used|saw|wore|with me|carried|carrying)[^.]{0,55}(?:after|once|when)[^.]{0,20}"
                       r"(?:left|leaving|off|got out|stepped|arrived|unloaded|exited|reached)|"
                       r"(?:after|once)[^.]{0,20}(?:ride|arrival|getting|got|stepp|left|leaving)[^.]{0,44}(?:still |had|saw|used|carried)")
    return identifiable, shuttle and not later


def _app(s):
    offline = s(r"offline|off line|unplugged|disconnect|no (?:phone |cell |mobile |working |live |data )?"
                r"(?:service|internet|signal|reception|coverage|connection|network|data|wifi|wi fi|bars|access)|"
                r"without (?:any |a |an |the |live |active |reliable |mobile |data |phone |internet )*"
                r"(?:service|internet|signal|reception|coverage|connection|network|wifi|wi fi|access|being online|connecting|going online|data)|"
                r"(?:lose|lost|drop|cut) (?:the |my |our |a )?(?:internet|network|signal|connection|wifi|wi fi|service|coverage)|"
                r"(?:reception|signal|service|connection|internet|network|data|radio|wifi|wi fi)\w* [^.]{0,17}"
                r"(?:out|drop|lost|disappear|off|down|dead|gone|fails|unavail|cuts|back|unreliable)|"
                r"airplane mode|flight mode|flights?|off the grid|dead zone|out of (?:range|coverage|service)|"
                r"cannot (?:connect|get online)|not connected|reconnect|back online|sync later|queue|cached?|"
                r"store\w* locally|local cop|saved? (?:to|on) (?:the |my )?(?:device|phone|tablet)|"
                r"(?:wait|work|edit|read|browse|view)[^.]{0,32}(?:online again|back in town|tunnel|subway|plane|mountain)")
    mention = s(r"(?:offline|off line|without (?:internet|a connection|a network|wifi|service))[^.]{0,32}"
                r"(?:already|fine|works|is great|is okay|is good|is enough)|"
                r"already [^.]{0,28}(?:offline|without|download|local)|"
                r"(?:no need|do not need|do not want|not asking|not interested|not looking)[^.]{0,30}(?:offline|without|work|edit|access)|"
                r"warning|notify|notification|tell me|alert|retry|indicator|status|let me know|"
                r"export|in another|different app|outside (?:the|your) app|printed?|on paper|pdf|"
                r"only (?:need|want) [^.]{0,20}(?:back online|reconnect|connection)|faster sync")
    strong = s(r"(?:let|allow|could|want|need|able|please|can|like)[^.]{0,55}(?:edit|work|read|browse|open|view|write|offline access|queue|keep using)[^.]{0,40}"
               r"(?:offline|without|no (?:signal|reception|connection|network)|out of range|disconnected)|"
               r"(?:queue|save|keep) (?:my |the |our )?(?:changes|edits|notes) (?:locally|until|on)")
    per = s(r"(?:per|each|every|individual|particular|specific|certain|selected|different|some|chosen|named|single|one|separate|"
            r"two|only my|just my|only a|just a|personal|other|another|project by) (?:individual )?projects?\b|"
            r"(?:project\w*|workspace\w*) [^.]{0,28}(?:its own|individually|separately|i (?:pick|choose|select|want)|"
            r"independent|but not|different|at a time|specific|by project|only|override)|"
            r"which projects?|projects? to (?:make|keep|allow|download|pin|sync|save)|"
            r"(?:only|just|inside|within) (?:the |our |my )?(?:\w+ ){0,3}projects?\b|"
            r"without (?:affecting|changing)|leave the rest|all other|not (?:the |my )?(?:rest|other)|"
            r"(?:project|board)\b[^.]{0,50}\b(?:project|board)\b|project level|own (?:color|setting|default)")
    global_only = s(r"entire account|all (?:my |our |the )?projects? (?:at once|together|automatically|equally|the same)|"
                    r"account wide|globally|whole account|for everything|everywhere|no (?:need for |separate )?(?:switch|control|setting)|"
                    r"automatically|do not want to (?:set|manage|choose)|for all (?:my |our )?projects")
    strong = strong and not s(r"another (?:app|program|viewer)|outside (?:the|your) app|pdf|only (?:a )?(?:file|export)")
    return offline and (not mention or strong), per and not global_only


def _play(s):
    everyone = s(r"everyone|everybody|every (?:single |last )?(?:person|one|team|player|seat|child|participant|member)|"
                 r"each (?:of |team|player|person|person|had|got|took|chose|picked|made|played|could)|"
                 r"all (?:\w+ )?(?:of us|players?|teams?|got|had|taken|traded|picked|played|made|took|chose|given|offered|managed|passed|decided|selected|finished|had a turn)|"
                 r"apiece|went (?:once )?(?:around|round) (?:the )?table|(?:a|one|two|first|full|whole|several) (?:complete )?(?:round|turns? each)|"
                 r"turns? (?:each|all around)|nobody (?:missed|was left|was skipped)|"
                 r"(?:last|final) (?:person|player|team|seat) (?:was |had |finally )?(?:offered|got|chose|took|made|finished|passed)|"
                 r"both (?:players|teams|sides|of us)|every seat")
    denied = s(r"compulsory|forced|mandatory|automatic|no (?:real |actual )?(?:choices?|turns?|decisions?|moves?)|"
               r"before (?:[^.]{0,45})(?:turn|move|try|play|decid|choic|decision|chance|act|pick|opportunit|offer|go\b)|"
               r"never (?:got|moved|played|had|made|offered|reached the (?:final player|last person|end of the table))|"
               r"still (?:waiting|thinking|to play|had not)|without (?:getting|having|taking|a turn|a chance)|"
               r"not (?:everyone|everybody|all|yet|had|been|offered|get |got |play|take|make|given|enough)|"
               r"only (?:the |one|two|three|four|half|some|picked|chose|set up|selected)|"
               r"first (?:team|player|person) (?:was |still |had )|missed (?:out|a turn|their)|"
               r"seat\w* (?:and|or) colo|teach|setup|set up|watched|spectat")
    voluntary = s(r"(?:then|after)[^.]{0,30}(?:everyone|each|all|every )[^.]{0,28}(?:chose|picked|choic|decid|decisi|chance|offer)")
    timed = s(r"tim(?:e|er) (?:limit|ran|was up|expired|rang|called|cut|stopped)|out of time|"
              r"clock|deadline|curfew|closing|closed|close[sd]?\b|shut|room |hall |venue |"
              r"slot|booking|reservation|table (?:back|needed|was needed|time)|"
              r"last (?:bus|train|ferry|ride|shuttle)|catch (?:a |the |our )|had to (?:go|leave|run|clear|pack|be out|give up)|"
              r"bell|buzzer|alarm|gong|whistle|ran out|schedule|expired|next (?:group|session|event|demo|round of players)|"
              r"called time|no time|end of (?:our|the) (?:day|session|shift)|time was called|by noon|at noon|early (?:score|scoring)")
    normal = s(r"as (?:the )?rules|part of (?:the )?(?:rules|game)|regular (?:end|timer|time)|"
               r"normal(?:ly)? (?:to|end|finish|time)|standard (?:timer|time)|built in|"
               r"ahead of|just in time|time to spare|on time|(?:finished|won|ended|scored|goal|complete)\w*[^.]{0,26}before|"
               r"(?:timer|bell|clock|buzzer) (?:rang |sounded |went off |buzzed )?(?:after (?:we )?(?:finished|scored|the end)|on schedule|as planned|exactly)|"
               r"played (?:through|to the end)|by (?:choice|agreement)|voluntarily|agreed|broke|broken|bored|lost interest|quit early")
    return everyone and (not denied or voluntary), timed and not normal


def _photos(s):
    duplicate = s(r"duplicate|copy\b|copies|version|crop|trim|filter|conver|black and white|monochrome|sepia|border|"
                  r"same (?:shot|picture|frame|moment|view|scene|photo|negative|express|image|exposure)|"
                  r"unchanged|nothing (?:new|changed|different)|indistinguish|identical|exactly alike|"
                  r"no (?:new|extra|additional|difference)|only (?:difference|change)|"
                  r"(?:already |we )?(?:have|kept|existing|filed) (?:the |this |a )?(?:same|one|shot|picture|image|file)|"
                  r"rotat|resize|brighten|contrast|lighten|sharpen|edited|edit\b|reprint|format|retouch|"
                  r"higher resolution|color correct|straighten|adjusted|just (?:another|the|a|our)|re ?scan")
    value = s(r"only (?:surviving |remaining |known |one |other |clear |usable )?(?:shot|view|photo|image|frame|copy|one|file|record|picture|negative|version|print|place)|"
              r"all (?:that|we)|lost (?:the|our|my)|(?:original|copy|file) (?:is |was )?(?:gone|lost|missing|destroyed)|"
              r"no other|never (?:seen|had)|(?:different|another|side|rear|new|wider|second|opposite|other) (?:angle|view|moment|express|side|stage|detail|person|event|object|action|shot|perspective)|"
              r"includes|extra (?!border|space)|since the (?:previous|last)|"
              r"now (?:i |we |you |there|visible|readable|shows?|appears?|can|see|reveals?)|"
              r"(?:can|could|able to|lets? (?:me|us|you)|finally) (?:now |actually |clearly )?(?:read|see|make out|count|recognize|identify|show|distinguish)|"
              r"reveals?|visible|legible|readable|previously hidden|cut off|cuts off|disappeared|missing from|not in (?:the|our)|"
              r"has (?:moved|changed|appeared)|was not (?:in|visible)|could not (?:see|read|make out)")
    if s(r"no (?:new|extra|additional|other) (?:details?|information|content|features?)|nothing (?:new|more)|still (?:illegible|cannot)|not (?:visible|readable|legible)"):
        value = False
    unknown = s(r"do not know|no one knows|have no idea|not known|uncertain|might|maybe|may have|perhaps|possibly|probably|seems|looks like|guess|suspect|i think|i believe|"
                r"could (?:be|have)|unclear|unknown|cannot (?:tell|place|remember|say|identify|locate|confirm|recall)|"
                r"not (?:sure|certain|clear|known|confirmed)|no (?:idea|clue|record|location|name)|"
                r"somewhere|anywhere|either| or |unsure|vague|unidentified|unnamed|which (?:town|side|road|park|village|one)|"
                r"points? (?:to|toward)|only (?:says|calls|reads)|in the distance|in the background|on the horizon|"
                r"where (?:i|we|the photographer) (?:stood|was|were)|unmarked|no way|forgot|lost the (?:label|location)|unlabeled")
    known = s(r"confirm|checked|verified|coordinates|gps|geotag|location (?:is|recorded)|(?:certain|sure|know exactly|definitely|after all)|"
              r"(?:taken|photographed|stood|shot|snapped|camera|captured|photographer|standing|was|were|took|tripod|made) [^.]{0,27}(?:at |in |inside |on |from |outside )")
    named = bool(re.search(r"\b(?:at|in|on|near|inside|just outside|outside|by|beside|from|of|was|is|location:?|confirm\w*) (?:the )?(?:[A-Z][a-z'-]+(?:'s)? )?[A-Z][a-z'-]+\b", s.original))
    confirmed = s(r"confirm|checked|verified|(?:gps|geotag|coordinates|notes|caption) (?!just|only)[^.]{0,22}(?:say|give|put|place|locate|pinpoint)|definitely|after all")
    subject = s(r"(?:view|photo|picture|shot|image) (?:is )?of |(?:shows?|depicts?|looking (?:at|toward)|faces?) ")
    return value or not duplicate, (confirmed or (not unknown and (named or known) and (known or not subject)))


def _costume(s):
    waiver = s(r"waiv|forgave|forgiven|signed off|wrote off|written off|excused|does not need to come back|"
               r"need not|not required|(?:desk|staff|librarian|we|i|manager|wardrobe|library|clerk) (?:has |have )?(?:approved|accepted|agreed|took|cleared)|"
               r"(?:substitute|substitution|replacement|swap|exchange) (?:has |had |was |is |been )*(?:approved|accepted|agreed|cleared)|"
               r"as agreed|accounted for|approved (?:substitute|replacement|swap)")
    missing = s(r"missing(?! (?:a |its |one |two |the )?(?:button|bead|zipper|snap|sequin|hook|fastener|buckle|stitch|trim|lace|thread))|lost\b|vanished|waiting|unaccounted|unreturned|cannot find|left (?:at|in|behind)|without (?:its|the|a|one)|"
                r"still (?:at|in|with|out|to|away|on (?:tour|loan|hire|the way|location)|owes|off|due|somewhere|holding)|"
                r"(?:has|have|did|is|was|are|were|do) not (?:yet |been )?(?:come|arriv|made|found|turn|return|bring|brought|back|check|receiv|get|got|see|show)|"
                r"not (?:yet|back|here|in|returned|home|checked|arrived)|"
                r"except|apart from|all but|only (?:one|two|three|four|half|a |\d)(?! (?:\w+ )?(?:on loan|borrowed|out\b|lent|item out|thing out|piece out|ever borrowed))|in (?:the )?(?:post|mail|transit)|"
                r"on (?:its|the|their) way|tomorrow|next week|due back|will (?:return|bring|send|drop)|"
                r"borrower (?:says|reported|has)|kept|keeping|none of|nothing|replacement|substitut|swap|instead of|"
                r"never (?:turned|came|returned|arrived)|nobody|no one|short (?:of|one)|else is back")
    unresolved = s(r"not (?:been |yet )?(?:accepted|agreed|approved|waived)|still waiting|pending|awaiting|nobody|no one|not signed|not cleared|"
                   r"(?:librarian|desk|we) (?:refused|rejected|declined)")
    clean = s(r"clean\b|spotless|washed|gone\b|came (?:right )?off|brushed (?:away|off|out)|"
              r"(?:got|cleaned|wiped|washed|removed|lifted|scrubbed|brushed|took|dusted)[^.]{0,42}(?:off|out|away)|"
              r"no (?:longer|marks|dirt|stains|odor|smell|trace|sign)|looks fine|pristine|laundered|no need to (?:wash|clean)|"
              r"might|may have|possibly|could (?:have|be)|suspect|afraid|worr|nobody's checked|seems? like")
    soil = s(r"mud|powder|dirt|stain|smell|odou?r|scent|stink|reek|campfire|sweat|damp|smoke|musty|dust|glitter|glue|"
             r"sticky|residue|smudge|make ?up|face paint|mascara|lipstick|rouge|paint|chalk|grease|greasy|sap\b|oil|soot|"
             r"grime|grimy|soil|crumb|sand\b|spilled|splash|splatter|mould|mold|mildew|lint|hair\b|fur\b|"
             r"chocolate|coffee|wine|tea\b|juice\b|sauce|food\b|grass\b|wax\b|gunk|mark\b|marks\b|streak|wet\b|"
             r"need\w* [^.]{0,20}(?:wash|clean|laundr|scrub|rinse|wipe)|unwashed|messy")
    remains = s(r"still (?:there|visible|smell|has|have|on|damp|wet|sticky|stain|dirty|a )|remain|"
                r"even after|despite|would not (?:wash|come)|did not (?:come|wash|remove)|left (?:a|on)|"
                r"(?:but|though|except)(?! no | without )[^.]{0,38}(?:spot|stain|streak|odor|dirt|dust|smell|mud|powder|sticky)")
    return (waiver or not missing) and not unresolved, soil and (not clean or remains)


def _choir(s):
    rhythmic = (r"hurr(?:y|ied|ies)|rush|speed(?:ing|s| up)|sped|slow(?:ed|ing|s|er)|accelerat|drag|late\b|early\b|ahead|behind|"
                r"out of (?:sync|step|time)|off (?:the )?(?:beat|time|rhythm|pulse)|apart|slip|stumble|stagger|"
                r"lost (?:the |a |an? |our )?(?:beat|pulse|count|time|tempo|rhythm|place)|"
                r"(?:drop|add|skip|miss|extra|lose|gain|short|cut|stretch|steal|steal|insert|omit|lengthen|shorten|forgot)\w*"
                r"[^.]{0,18}(?:beat|measure|bar|rest|count|pulse|time)|"
                r"(?:beat|count|measure|bar|tempo|rhythm|pulse)\w* [^.]{0,20}(?:before|after|drift|slip|lost|fell|wobbl|vanish|sped|off|faster|unsteady|unravel|accelerat)|"
                r"catch up|fell out|ran away|unravel|double time|different (?:speeds|tempos|times)|"
                r"uneven|not together|not in time|too (?:fast|slow|soon|long|short)|came in (?:separately|first)|faster")
    timing = False
    for clause in re.split(r"[.;]|\b(?:but|though|while|however|except|whereas)\b", s):
        c = Line(clause)
        if c(r"(?:a single|only one|one|lone|single|just (?:the|a|one)) (?:\w+ )?(?:tenor|voice|person|soloist|alto|bass|soprano|singer|member|baritone|child|kid)|"
             r"conductor's (?:request|instruction|cue|plan)|soloist|on purpose|intentional|written|as (?:marked|planned|directed|scored|asked)|asked (?:for|them)|deliberat|conductor (?:wanted|asked|said|pointed)|"
             r"by design|ritardando|nobody|no one|never|did not|without (?:ever )?(?:missing|losing|dropping)|kept the beat|no (?:one|change|problem|rush|drift)"):
            continue
        if c(rhythmic):
            timing = True
    pitch = s(r"first|opening|open\b|starts?|starting|started|began|begin|initial|entrance|entry|entries|"
              r"reentry|re entry|attack|came (?:back )?in|come (?:back )?in|return|after (?:the |a )?(?:pause|rest|break|silence)|"
              r"find (?:their|the|our|a) (?:pitch|note|key)|wrong (?:key|pitch|note)|pitch (?:pipe|cue)|piano|cue")
    uncertain = s(r"wrong|flat|sharp|too (?:low|high)|out of tune|off (?:pitch|key)|note (?:above|below|low|high)|"
                  r"semitone|tone (?:low|high)|key (?:higher|lower)|not sure|unsure|uncertain|could not|cannot|"
                  r"struggl|search|guess|fish|hunt|hesita|waver|nobody|no one|lost|missed|forgot|"
                  r"(?:need|ask|wait|rely|relied|depend|play|give|gave|feed|hum|sing(?!er)|sound)\w* [^.]{0,32}"
                  r"(?:piano|note|help|cue|pitch|chord|key|it for|it to|reference|tuning|fork|pipe)|"
                  r"until (?:i|the)|helped them|had to (?:play|give|hum)|drifted (?:in|into) (?:on|the)|different (?:notes|keys)|"
                  r"no (?:idea|clue)|not (?:know|find|settle|agree)|off by")
    solved = s(r"(?:next|final|last|second|latest|another) (?:run|pass|time|try|attempt|take)[^.]{0,64}"
               r"(?:alone|without|unassisted|on their own|right|nailed|correct|in tune|clean|perfect)|"
               r"without (?:my |a |the |any )?(?:help|cue|prompt|pitch|piano)|on their own|unassisted|"
               r"nobody missed|no one missed|no trouble|no (?:cue|help|problem)|"
               r"(?:opening|entrance|first|started|came in|starting|began)[^.]{0,34}(?:confident|right|clean|correct|in tune|nailed|perfect)"
               r"[^.]{0,40}(?:then|later|halfway|middle|end|last)")
    solved = solved or s(r"unaided|independently|without prompting|without help|"
                          r"(?:one|a single|lone|single) (?:singer|alto|voice|tenor|bass|soprano|person|soloist)"
                          r"[^.]{0,40}(?:first|start|wrong|flat|sharp|opening|pitch)[^.]{0,32}(?:others|rest|group)")
    return timing, pitch and uncertain and not solved


def _study(s):
    stress = s(r"stress|syllable|accent|emphasis|emphasiz|emphasis|emphasi[sz]e|stronger|strongly|heavier|"
               r"louder|weight|prominen|lean(?:ing|ed)? on|beat\b|punch|which (?:part|half|bit|sound)|"
               r"where (?:the )?(?:force|voice|pressure|beat)|hit (?:the )?(?:wrong|last|first|second|middle|end)")
    fine = s(r"always stress (?:the )?(?:right|correct)|right (?:away|on (?:my |the )?first|every|from|the first)|first (?:time|try|attempt)|correct from|knew [^.]{0,24}(?:stress|accent|syllable) (?:from|already)|always (?:get|got|knew|right)|"
             r"(?:stress|accent|syllable|emphasis)[^.]{0,28}(?:was|is|came|went|remains?|seems?) "
             r"(?:always |just |perfectly )?(?:fine|easy|correct|right|clear|no problem|natural|okay|ok|perfect)|"
             r"no (?:problem|issue|trouble|difficulty|mistake)|never (?:miss|had trouble|wrong)|"
             r"only (?:pronunciation )?(?:problem|issue|difficulty|mistake|error) (?:is|was) (?:the )?(?:vowel|consonant|sound|spelling)|"
             r"sentence (?:stress|accent|emphasis)|contrast|highlight|which word|word[s]? (?:itself|themselves) (?:was|were) fine|"
             r"stress\w* (?:the )?(?:wrong|right|first|last|second|other) word|(?:wrote|missed|forgot) (?:the )?(?:accent mark|written accent)")
    unit = s(r"idiom|expression|set (?:pair|phrase|response|form|greeting|saying|combination|way)|"
             r"as (?:one |a |an )?(?:whole|unit|pair|chunk|single|expression|block|fixed|package)|"
             r"fixed (?:phrase|form|unit|expression|pair|combination|greeting|wording)|collocation|collocate|pairing|phrasal|proverb|saying\b|formula|stock (?:phrase|answer|response)|"
             r"polite (?:reply|response|way)|standard (?:reply|response|phrase|greeting)|"
             r"(?:cannot|does not|do not|would not) (?:translate|guess|work out|make sense)|"
             r"literally|not literal|word for word|together (?:mean|make)|(?:go|belong|used|come|learn|memorize|keep|say|said) [^.]{0,18}together|"
             r"(?:usual|natural|customary|common|conventional) (?:way|phrase|pair|combination|wording)|"
             r"(?:go|goes|fit|belong) together|learn (?:both|the entire|the whole)|special (?:sense|meaning)|more than (?:its|the)|"
             r"it (?:actually |really |also |can )?means? (?:to |something|the same)|words? (?:for|mean) something else") or bool(re.search(r'"[^"]+ [^"]+" (?:can |actually |really )?(?:means?|stands? for|is how)', s))
    literal = s(r"nothing idiom|not (?:an? )?(?:set |fixed |special |idiom|expression)|just (?:an? )?(?:normal|ordinary|literal|example|regular|random)|"
                r"throwaway|no (?:idiom|special meaning)|made up (?:a |the )?(?:sentence|example)|literally (?:describ|means? exactly)|"
                r"(?:perfectly|completely|purely|entirely|quite) literal")
    return stress and not fine, unit and not literal


def _picnic(s):
    t = s.omit(r"(?:store |shop |pre |already |ready |bought )?(?:baked|toasted|roasted|grilled) (?:bread|roll|nut|peanut|pepper|chicken|veg|tomato|potato|shell)\w*|"
               r"(?:no|without (?:an? )?) (?:bake|oven)|no oven|oven free|no baking|not need (?:an )?oven")
    oven = t(r"oven|bake|baking|roast|broil|preheat|sheet pan|gas mark|degrees|according to|as (?:directed|instructed|described) (?:in|on)|"
             r"separate (?:recipe|instructions?|leaflet)|not (?:clear|sure)|does not (?:say|specify)|unspecified")
    alternative = t(r"(?:oven|bake|baking|roast|broil|toast|heat|warm)[^.]{0,54}"
                    r"(?:optional|if (?:we|you)|or (?:use |in |on |a |the |an )*(?:pan|skillet|microwave|stove|hob|grill|fry|steam|boil)|not required|can be skipped)|"
                    r"(?:optional|skip|instead of|rather than|do not need|without|alternative|either|choice|no need|can avoid|omit)[^.]{0,45}"
                    r"(?:oven|bake|baking|roast|broil)|"
                    r"(?:microwave|pan|stove|skillet|hob|grill|steam)[^.]{0,28}(?:or|instead)[^.]{0,15}(?:oven|bake|roast)|"
                    r"(?:stove|microwave|skillet|pan|hob|grill)[^.]{0,30}(?:alternative|instead|option|version)|fine cold|works? cold")
    hand = s(r"by hand|in (?:one|your|their|the) hand|finger|handheld|strawberr|dipped (?:fruit|berries)|pick (?:it|them|one|up)|no (?:fork|spoon|utensil|cutlery)|hold (?:one|them|it)|"
             r"bars?\b|square|strip|rod|stick[s]?\b|skewer|toothpick|bite|pieces|wedge|"
             r"balls?\b|slice|chunk|patty|patties|sandwich|wrap|roll|buns?\b|pocket|parcel|sealed|tortilla|"
             r"muffin|pretzel|cookie|biscuit|brownie|cake|scone|cracker|bread|chips?\b|toast|"
             r"tart|(?:mini |hand |individual |small |little )?pies?\b|pastry|pastries|turnover|pita|pitta|pinwheel|cone|fritter|dumpling|taco|"
             r"burrito|bites?|grip|firm|sturdy|holds? (?:their|its|together|shape)|solid|portable|easy snacking|"
             r"wrapped|bundle|spear|stuffed|poppers?|kebab|kabab|kebob|cubes?|each one|pass around|eat (?:whole|on the go)")
    utensil = s(r"spoonful|spoon (?:it|them|the|up|into)|(?:bring|need|with|using|pack|use|a|takes?|requires?|provide|eaten with) "
                r"(?:a |some |the |an? little |little |plastic )?(?:teaspoon|spoon|fork|cutlery|utensil)|"
                r"forks|spoons|loose|soup|stew\b|yogurt|pudding|custard|porridge|crumble|bowls?|ramekin|jars?|cups?\b|mugs?|drinks?|"
                r"saucy|runny|fall\w* apart|too soft|liquid|smoothie|ladle|pourable|needs? (?:a )?plate|cannot (?:pick|hold)|"
                r"falls apart|messy|too sticky|served? (?:on|in) (?:a |individual |small |the )?(?:plate|dish|tub)")
    explicit = s(r"without (?:a |any )?(?:fork|spoon|utensil|cutlery)|(?:fork|spoon|dip)\w* (?:is |are )?optional|eat\w* (?:them |it )?(?:with (?:our |your |their )?hands|by hand)|finger food")
    return not oven or alternative, explicit or (hand and not utensil)


def _walk(s):
    # The end of a range, and all the legs and stops, count towards noon.
    t = s.numbers().replace("midday", "noon")
    t = re.sub(r"\b(?:an?|1) hour and (?:a |1 )?half\b", "1.5 hours", t)
    t = re.sub(r"\b(?:an?|1) hour and (?:a |1 )?quarter\b", "1.25 hours", t)
    t = re.sub(r"\b(?:an?|1|another) hour\b", "1 hour", t)
    t = re.sub(r"\b3 quarters? (?:of )?(?:an? )?hour", "45 minutes", t)
    t = re.sub(r"\b(?:a )?quarter (?:to|before) (?:noon|12)\b", "11:45", t)
    t = re.sub(r"\b(?:a )?quarter (?:past|after) (\d+)", r"\1:15", t)
    t = re.sub(r"\bhalf (?:past )?(\d+)", r"\1:30", t)
    t = re.sub(r"\b(\d+)(?: minutes?)? (?:to|before|short of) (?:noon|12)\b",
               lambda m: f"11:{60 - int(m[1]):02d}", t)
    t = re.sub(r"\b(\d+)(?: minutes?)? (?:past|after) (?:noon|12)\b", r"12:\1", t)
    t = re.sub(r"\bnoon\b", "12:00", t)
    t = re.sub(r"\b(\d+) (?:to|or|and) (?:as (?:long|much) as )?(\d+) (minutes?|hours?)", r"\2 \3", t)
    t = re.sub(r"\b\d+(?:\.\d+)? (?:minutes?|hours?) (?:to|or) (?:as (?:long|much) as )?(?=\d+ (?:minutes?|hours?))", "", t)
    t = re.sub(r"\b(\d+)(?: o'clock)? (?:oh )?([0-5]?\d)\b(?! (?:minute|hour|mile|lap|time))", r"\1:\2", t)
    # Prefer explicit finish times. Ignore superseded times and duration numbers.
    start = end = None
    portions = []
    t = Line(t)
    for m in re.finditer(r"\b([1-9]|0[1-9]|1[0-4])(?::(\d{1,2}))?(?: ?([ap])\.?m\.?| o'clock)?\b"
                         r"(?![.]\d| ?(?:minutes?|mins?|hours?|hrs?|kms?|miles?|laps?|loops?|times|rounds?|identical|repeats?))", t):
        left = Line(re.split(r"[.;]", t[:m.start()])[-1][-50:])
        right = Line(t[m.end():m.end()+22])
        hr = int(m[1])
        if hr <= 5 and not m[2] and not m[3] and not left(r"at $|by $|until $"):
            continue
        if m[3] == "p" or (hr < 6 and m[3] != "a"):
            hr += 12
        clock = hr * 60 + int(m[2] or 0)
        ending = left(r"finish|ends?\b|ending|over\b|home|back (?:at|by|before)|return|complete|done|arrival|arrive|get (?:back|in|to the end|home)|reach|due |"
                      r"no later than|until|wrap|conclude|will be back|latest|at the end|expect to be|be through|by $") or right(r"finish|end time|arrival|return")
        beginning = left(r"start|set out|leave|leaving|depart|meet|from |setting off|set off|begin|head out|off at") or right(r"start|depart|meet|leave")
        if ending and not right(r"start|departure"):
            end = clock
        elif beginning or start is None or left(r"now|instead|changed|moved|delayed|revised|at $"):
            start = clock
        else:
            end = clock
    if end is not None:
        adjust = re.search(r"\b(\d+(?:\.\d+)?) (hour|minute)s? (later|earlier)", t)
        if adjust:
            end += float(adjust[1]) * (60 if adjust[2] == 'hour' else 1) * (1 if adjust[3] == 'later' else -1)
    else:
        for m in re.finditer(r"\b(\d+(?:\.\d+)?) ?(h(?:ou)?rs?|h|minutes?|mins?|m)\b", t):
            n = float(m[1]) * (60 if m[2].startswith('h') else 1)
            before, after = Line(t[max(0,m.start()-48):m.start()]), Line(t[m.end():m.end()+43])
            if before(r"(?:includes?|including|already (?:includes|counted)|no |skip|instead of|without|cancelled|canceled)[^.]{0,15}$"):
                continue
            if after(r"each way|either way|both ways|in each direction|each direction|out and the same back|and as long back|each leg"):
                n *= 2
            elif before(r"each lap|per lap|a lap|each round|one lap|one circuit|identical|repeat|same [^.]{0,12}twice|\d+ $") or after(r"per (?:lap|loop|circuit)|(?:a|each) (?:lap|loop|circuit)|lap|loop[s]\b|circuits\b"):
                count = re.search(r"\b(\d+) (?:identical |same |full |walking |complete |separate |more |\d+ minute )*(?:lap|round|circuit|loop|time)", t)
                if count:
                    n *= int(count[1])
                elif t(r"twice|2 laps|2 loops|2 circuits"):
                    n *= 2
            portions.append(n)
        if start is not None and portions:
            end = start + sum(portions)
        elif start is not None and not t(r"start|leave|departure|set (?:out|off)|meet"):
            end = start
    timely = end < 720 if end is not None else t(r"before (?:12|lunch)|in time for lunch")
    r = s.omit(r"(?:no|not|without|never|avoid|avoiding) (?:any |a |the )?(?:repeat|backtrack|doubl|retrac|overlap|shared|same|walk\w* twice)\w*")
    repeat = r(r"out and back|there and back|up and down|twice|second time|a second pass|a second lap|again|"
               r"retrac|double back|doubling back|doubled back|backtrack|repeat|overlap|"
               r"same (?:\w+ ){0,3}(?:road|path|way|stretch|lane|route|trail|bridge|alley|bank|street|track|sidewalk|footpath|section|bit|steps|lap|mile|block|ground|approach|walkway|gates?|segment|track|pavement)|"
               r"shared (?:first|last|part|stretch|approach|path|road|segment|section|mile|bit|track)|"
               r"share (?:the |a |an |one |our |their |some |part)|common (?:section|path|stretch|approach)|"
               r"back (?:along|down|up|over|the way|on the same|the same)|turn (?:round|around)|reverse|reversing|"
               r"(?:two|three|four|\d+) (?:identical|laps|times|rounds|circuits)|each way|both ways|both directions")
    transport = r(r"(?:bus|train|ride|tram|taxi|boat|ferry|shuttle|lift|drive|car|van|cycle|coach)\b[^.]{0,30}(?:back|return|home|same|retrace)|"
                  r"(?:back|return|home|repeat|same|reverse)[^.]{0,26}(?:bus|train|ride|tram|taxi|boat|ferry|shuttle|lift|drive|car|van|coach)\b")
    foot = r(r"(?:same|shared|twice|again|repeat|retrac)[^.]{0,44}(?:on foot|walk)|"
             r"(?:on foot|walk)[^.]{0,54}(?:same|twice|second time|repeat|retrac)|walking laps|out and back on")
    distinct = s(r"share no|no (?:common|shared|repeat|overlap)|one way|entirely different|different (?:way|path|route|trail|road)|"
                 r"cross(?:es)? (?:itself|at|each other)|separate (?:lanes|paths|routes|trails)|"
                 r"(?:same|only) (?:point|place|spot|start|finish|crossing)|nothing (?:twice|repeated|in common)")
    return timely, repeat and (foot or not (transport or distinct))


def _mascot(s):
    t = Line(re.split(r"(?:forget that|scrap that|never mind|ignore that|drop that idea|cancel that|instead,|actually,)", s)[-1])
    shape = t(r"stick\w* (?:up|out|way)|pok\w* (?:out|above|up|past|beyond|through)|protrud|jut|"
              r"outside (?:the |our |its )?(?:body|edge|outline|contour|shape|head)|"
              r"(?:rise|rising|reach|extend|come|push|grow|pass|sweep|go|project|sit|hang|show|stretch|curl|fl[yie]|waving)\w* "
              r"(?:\w+ ){0,3}(?:above|out|beyond|over|past|outside|behind|below)|"
              r"(?:above|past|beyond|behind|below|over|out of) (?:its |our |the |his |her )?(?:head|edge|ear|shoulder|body|outline|silhouette|foot|side|back|top)|"
              r"(?:make|change|alter|reshape|round|flatten|widen|narrow|stretch|squash|shorten|lengthen|extend|enlarge|shrink|reduce|cut|chop|clip|trim|drop|raise|lower|move|remove|add|give|tuck|lift|put|swap|replace|fold|wave)"
              r"\w* [^.]{0,34}\b(?:tail|ears?\b|nose|beak|snout|horn|wings?\b|hair|hat|crown|arm|feet|legs?\b|fin\b|head|shoulder|body|belly\b(?! patch)|cape|spike|feather|outline|silhouette|contour|whisker)|"
              r"(?:character|figure|mascot|body|head|tail|ears?|horn|leg|foot|paw|snout|arm|hat|face|wing|torso|beak)[^.]{0,40}"
              r"(?:taller|shorter|higher|wider|narrower|slimmer|fatter|longer|bigger|smaller|rounder|pointier|lower|flatter|pointed|tucked|sticking|curled|high\b|squarer)|"
              r"chop the top|standing (?:up|on)|different pose|change (?:the |its )?pose|side profile|spread (?:its |the )?wings")
    inside = t(r"(?:inside|within|clear of) (?:the |its |our |current |existing |old )*(?:outline|face|shape|edge|body|silhouette|contour)|"
               r"(?:same|unchanged|existing|identical|original) (?:outer |outside )?(?:shape|silhouette|contour|outline)|"
               r"(?:outline|silhouette|shape|outer edge|contour) (?:alone|unchanged|intact|as is|stays|the same|exactly|fixed|does not change)|"
               r"without (?:altering|changing|touching|moving|breaking)|whole (?:drawing|image|character|figure|mascot)|"
               r"thicken|line weight|thicker line|outline (?:color|colour|thickness|thicker|thinner|heavier|lighter|darker|bolder)|patch|color of|colou?r the|paint the|recolor|shade the|pattern on|background")
    alternate = s(r"one (?:with|version|copy|option|look|design)[^.]{0,68}(?:another|one without|the other)|so (?:we|i) can (?:decide|choose|compare)|compare|comparison|side by side|next to|before (?:we |i )?(?:decid|choos|pick)|"
                  r"separate|alternative|alternate|option|another (?:version|look|one)|"
                  r"special|edition|seasonal|holiday|festival|variant|variation|"
                  r"(?:both|two|second|different|extra|another) (?:looks?|versions?|designs?|options?|drawings?|mascots?|poses?|styles?|treatments?)|"
                  r"keep (?:the |our |my |a )?(?:usual|normal|standard|original|old|existing|current|regular|first|other)|"
                  r"keep [^.]{0,35}(?:too|also|for|as well|and make|alongside|still|around)|"
                  r"do not (?:lose|throw|discard|replace|overwrite|delete|retire)|still (?:want|need|use)|alongside|as well as|"
                  r"for (?:the |our |a )?[\w ]{1,24}(?:and|but|,|while)[^.]{0,45}for |"
                  r"(?:only for|just for|for (?:our |the )?\w+ only)|one with [^.]{0,44}(?:one|another|without)|"
                  r"leave [^.]{0,24}(?:original|usual|existing|current|master) (?:alone|as is|intact|unchanged)")
    single = s(r"everywhere|all our|on all|across all|only (?:one|the new)|(?:only |single )one version|retire|replace the (?:old|current|existing|original)|"
               r"no need to keep|do not keep|no (?:alternate|alternative|separate|second)|backup|both formats|same (?:image|artwork|file)|"
               r"forget that|instead of the old")
    return shape and not inside, alternate and not single


def _mail(s):
    remove = s(r"unsubscrib|(?:take|get|strike|drop|remove|cross|scratch) [^.]{0,44}(?:off|from|out of|your list)|"
               r"(?:off|remove|quit|leave) (?:of )?(?:your |the |this |that )?(?:email|mailing|digital|list|newsletter)|"
               r"(?:end|stop|cancel|quit|drop|discontinue|delete|remove|halt|cut|terminate|skip|finish|turn off|opt out|sign off|close|forget)"
               r"\w* [^.]{0,40}(?:email|e mail|newsletter|inbox|messages?|electronic|digital|subscription|sending|mailing|bulletin|list)|"
               r"(?:e ?mail|subscription|digital|newsletter|bulletin|mailing|message|list)\w* [^.]{0,38}"
               r"(?:stop|cancel|end\b|remove|discontinu|enough|no longer|switched off|turned off)|"
               r"no (?:more |future |further |more future )?(?:e ?mail|electronic|digital|newsletter|bulletin|messages?|mailings?)|"
               r"(?:do not|rather not|no longer|never) [^.]{0,22}(?:e ?mail|digital|newsletter|bulletin|messages?|inbox|mailing)|"
               r"(?:paper|print|post|hard cop|physical)\w* (?:edition |copies |version |copy )?only|"
               r"(?:switch|move|change|swap|replace)[^.]{0,30}(?:paper|print|post|hard cop|physical)|"
               r"(?:paper|print|post|hard cop|physical)[^.]{0,30}instead of (?:the |my )?(?:email|digital|electronic)|"
               r"only want (?:the )?(?:paper|print|hard cop)|no more online|last email|last digital|i'm done with|never (?:send|email)|stop sending")
    keep = s(r"pause|suspend|break|while (?:i|we)|until|for (?:a |the |one |two |three |this )?(?:month|week|summer|winter|holiday)|"
             r"temporar|resume|start [^.]{0,20}again|reminder|less often|frequency|keep (?:me|sending|my|the email|the digital)|"
             r"still (?:send|want|receive|get|need) [^.]{0,15}(?:email|digital)|"
             r"new (?:inbox|address|email)|change (?:the|my) address|instead of (?:weekly|monthly)|"
             r"(?:do not|not asking to|no need to) (?:remove|stop|cancel|unsubscribe|take|drop)|"
             r"as well as|in addition|also (?:get|keep)|both (?:email|paper|print|version)")
    override = s(r"(?:actually|instead|changed my mind|after all)[^.]{0,50}(?:take|stop|unsubscribe|remove|end|cancel)|"
                 r"permanently|for good|altogether|entirely")
    printed = s(r"paper|print|hard ?cop|physical|mail\b|mailed|postal|by post|post me|post (?:it|a |the )|in the post|"
                r"pick up|pickup|front desk|put aside|set aside|reserve|collect|deliver|hold [^.]{0,24}(?:copy|copies)|"
                r"(?:send|leave|get|save|give|keep|spare|put by|order)[^.]{0,25}(?:cop(?:y|ies))")
    passive = s(r"borrow|myself|print (?:it|the|them|this|one|my own) (?:myself|at|on)|"
                r"(?:still|do you|does|is there|are there) (?:still )?(?:offer|have|put out|make|produce|print|available|any|a paper|a print)|"
                r"(?:paper|print)\w*[^.]{0,26}(?:available|exist|cost|price)|"
                r"comparing|options|considering|before decid|only asking|just (?:curious|wondering|checking)|just a question|"
                r"(?:do not|no\b|not\b|never|stop|cancel|skip|decline|do without)[^.]{0,28}"
                r"(?:paper|print|hard cop|physical|postal|mail me)|"
                r"(?:paper|print)[^.]{0,24}(?:not needed|stopped|cancel|my own|already)|"
                r"online only|email only|pdf|printable|print at home|in the past|used to get|already have")
    ask = s(r"(?:mail|send|deliver|reserve|save|hold|set aside|put aside|order|leave|post|switch|pick up|collect|want|would like|need|like) [^.]{0,35}(?:paper|print|copy|copies|hard cop|physical)|"
            r"(?:paper|print|hard cop|physical)\w*[^.]{0,32}(?:please|for me|going forward|instead|from now|waiting|sent|delivered|mailed)")
    return remove and (not keep or override), printed and (not passive or (ask and s(r"actually|changed my mind|on second thought")))


def _history(s):
    firsthand = s(r"i (?:was |am |still |can |could |did |used to |clearly |vividly |personally |even |distinctly |actually |once )*"
                  r"(?:remember|recall|hear|saw|see|smell|watch|feel|felt|stood|stand|snapp|sat|there|present|in |on |at |one of|among|help|took|made|went|walked|worked|live|played|sang|wore|marched|rode|carried|met |held|joined|ran |saw|attend|visit|open|jump|danc|wait|built|paint|cheer|paid|bought|slept|cook|ate |drank|witness|photograph|climb|ring|rang|ride|threw|drove|got |put |sold|handed|paid|delivered|served|counted|spent|crossed|looked|listened|volunteer|captured|filmed)|"
                  r"we (?:were |used to |often |all |would )?(?:danc|rode|held|sang|took|saw|filmed|met |built|welcom|arriv|stood|sat|played|wore|there|present|saw|watched|in |help|join|attend|built|live|walk|march|rode|ran|went|ate|bought|wait|sang|work|took|would|had)|"
                  r"that's me|my own (?:eyes|hands|ears|camera|memory)|i'm (?:in|the)|my (?:job|turn|first|hands|seat|shoes)|as a (?:child|kid)|myself")
    hearsay = s(r"(?:i |we )?(?:saw|see|watched|found|read|remember|recall|have|only know|learned|looked at|heard|hearing)"
                r"[^.]{0,25}(?:photo|picture|postcard|snapshot|film|footage|recording|stories|story|tale|clipping|article|newspaper|book|documentary|account|diary|letter|print|scan|report)|"
                r"remember (?:hearing|being told|reading|seeing a)|remember [^.]{0,20}(?:saying|telling)|"
                r"(?:only|all) (?:i|we) (?:know|have|saw|remember)|told me|i was told|i heard (?:that|about)|"
                r"before i was born|not (?:there|born|alive|present|in town)|did not (?:go|attend|witness|see|move)|wish i|"
                r"second hand|secondhand|never (?:saw|went|there|met|lived)|worked out|only from|according to|"
                r"apparently|supposedly|family (?:story|legend|lore)")
    witness = s(r"(?:i|we) (?:took|shot|snapped|made|filmed|recorded|painted|drew) (?:that|the|this|a|it)|"
                r"i was there|i was one of|that's me|i was in (?:the|that) (?:crowd|parade|photo)|my own eyes|remember being there")
    periods = set()
    for m in re.finditer(r"\b(?:1[5-9]|20)\d{2}(?:'s|s)?\b", s):
        before = Line(re.split(r"[.;,]", s[:m.start()])[-1][-60:])
        after = Line(s[m.end():m.end()+42].lstrip())
        provenance = before(r"found|discovered|published|printed|reprinted|scanned|digitized|bought the (?:photo|book)|"
                            r"donated|acquired|archived|catalog|years later|interview|(?:told me|heard (?:it|this|the story)) (?:back )?in $|scan made|image made|copy made|reproduced|"
                            r"read (?:it|about)|moved (?:here|to town)|born |wrote (?:it|this) down|posted|copied|dated the copy|recalled in")
        if after(r"^i (?:wrote|jotted|recorded my|found|saw a photo|saw a picture|read|heard|bought a|was told|came across)"):
            provenance = True
        if not provenance:
            periods.add(int(m[0][:4]) // 10)
    for n, word in enumerate("twenties thirties forties fifties sixties seventies eighties nineties".split(), 2):
        if s(word):
            periods.add(190 + n)
    for m in re.finditer(r"(?:'|\b)([1-9])0s\b", s):
        periods.add(190 + int(m[1]))
    uncertain = s(r"undated|no date|date (?:is |got )?(?:missing|lost|unknown|unclear)|"
                  r"turn of|years? (?:are |is )?(?:missing|illegible|unknown|unclear|lost)|not the event|"
                  r"only (?:the )?(?:print|copy|publication|recording|photo) (?:is |was )?dated")
    return firsthand and (not hearsay or witness), len(periods) == 1 and not uncertain


def _print(s):
    t = s.numbers()
    number = r"(\d+(?:\.\d+)?)"
    unit = r'(?:\s*(?:inch(?:es)?|in\.?|"))?'
    dims = []
    for m in re.finditer(number + unit + r"\s*(?:wide|across|width|long|tall|high)?\s*"
                         r"(?:by|x|×|and|,)\s*" + number + unit, t):
        dims.append((m.start(),float(m[1]),float(m[2])))
    for m in re.finditer(number + unit + r"\s*(?:on (?:a|each) side|square|per side|each way)", t):
        dims.append((m.start(),float(m[1]),float(m[1])))
    locked = t(r"no rotat(?!ion (?:restriction|limit|problem))|not (?:be |to |allowed to )?(?:rotat|turn|run sideways)|cannot (?:be )?(?:rotat|turn|run sideways)|"
               r"rules? out|feed direction|upright|orientation (?:is )?(?:fixed|locked)|fixed orientation|locked|"
               r"(?:rotation|turning|sideways) (?:is )?(?:not|forbidden|impossible|off|ruled)|must (?:go|stay|remain|run) (?:that|this|vertical|horizontal|as|the|in)|"
               r"grain|as drawn|wide (?:edge|side) first")
    if dims:
        pos,w,h = max(dims)
        if re.match(number + unit + r"\s*(?:high|tall)", t[pos:]):
            w,h = h,w
        if not locked and w > h:
            w,h = h,w
        split = w > 8 or h > 10
    else:
        split = t(r"(?:1[1-9]|[2-9]\d) inch|oversize|bigger than|too (?:long|wide|large|tall)")
    down = t(r"face (?:with [^.]{0,25})?against|ink [^.]{0,24}against|face down|facedown|(?:ink|print|design|image|printed|art|color)(?:ed|work)? (?:side |surface |face )?(?:goes |is |lies |facing |rests |placed |directly )*"
             r"(?:down|against|onto|toward|in contact|touch|meets)|"
             r"(?:press|put|rub|lay|place|set|iron|transfer|apply)\w* [^.]{0,28}(?:against|down onto|from (?:the )?back)|"
             r"iron on|through (?:the )?back|flip(?:s|ped)? (?:once|over)|single (?:flip|transfer)|one (?:flip|reversal)|"
             r"(?:heat|press|rub|iron) transfer|transfer paper")
    direct = t(r"(?:print|printing) (?:directly )?onto (?:the |our )?(?:final|actual)|direct\w* (?:on|to|print)|straight (?:on|to)|face up|faceup|peel and stick|sticker(?! design)|"
               r"fac(?:e|ing|es) (?:out|up)|printed (?:side|surface|face) (?:visible|stays up)|"
               r"no (?:transfer|flip)|twice|2 (?:flip|transfer|reversal)|second (?:time|transfer|flip)|double (?:transfer|flip)|"
               r"already [^.]{0,16}(?:mirror|revers|flip|backward)|"
               r"(?:file|artwork|image|art) [^.]{0,18}(?:backward|reverse[ds]|flipped|mirrored)|"
               r"(?:revers|mirror|flip)\w* [^.]{0,22}(?:already|in the file|in advance|before delivery)|pre (?:mirror|flip|revers)")
    auto = t(r"automatic|auto (?:mirror|flip|revers)|(?:machine|printer|driver|software|press|device|shop|setting)"
             r"[^.]{0,34}(?:revers|mirror|flip|handle|takes care)|(?:revers|mirror|flip)\w* (?:itself|for us|for me|by default)")
    off = t(r"turned off|switched off|off\b|disable|no (?:auto|mirror|flip|revers)|does not|will not|never|without (?:auto|the printer)")
    return split, down and not direct and (not auto or off)


_JOBS = {
    'j01': _sales, 'j02': _bugs, 'j03': _bulletin, 'j04': _meeting, 'j05': _field,
    'j06': _garden, 'j07': _books, 'j08': _lost, 'j09': _app, 'j10': _play,
    'j11': _photos, 'j12': _costume, 'j13': _choir, 'j14': _study, 'j15': _picnic,
    'j16': _walk, 'j17': _mascot, 'j18': _mail, 'j19': _history, 'j20': _print,
}


def predict(job: str, text: str) -> str:
    """Return yes/no bits in question order. Each example is independent."""
    t = text.lower().translate(str.maketrans("’‘“”–—‑‐", "''\"\"  --"))
    t = re.sub(r"(?<=[a-z0-9])-(?=[a-z])", " ", t)
    t = t.replace("can't", "cannot").replace("won't", "will not").replace("n't", " not")
    s = Line(" ".join(t.split()))
    s.original = text
    a, b = _JOBS[job](s)
    return ("1" if a else "0") + ("1" if b else "0")
