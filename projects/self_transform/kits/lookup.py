"""Name the repair kit for a customer's message, by rules and a weighted vocabulary (no model).

Usage: lookup.py CATALOG.json REQUESTS.jsonl OUT.json
Steps: name -> machine, serial -> revision, trouble -> job, option fitted -> exception, successor.
"""
import json
import re
import sys
from pathlib import Path

# --- Trouble vocabulary: job -> "weight pattern" entries, one per line or parted by ";;".
# " ~ " lets a few words of the same sentence stand between; every pattern starts at a word
# start and may match only a stem. An entry counts once; a job's score is the sum.
MARK = (r"(?:mark|spot|dot|speck|blot|stain|smudges?\b|smears?\b|streak|stripe|blemish|splodge|fleck|patch|lines?\b(?! up)|defect|"
        r"scratch|shadow|flaw|blob|echo|pattern|dash|shape|bars?\b|nick\b|dent)")
SHEET = r"(?:paper|sheet|page|a4\b|envelope)"
LID = r"(?:lids?\b|flap|hood|platen|cover|scanner|(?<!at the )top\b(?! to)|(?:document|sheet|original) feeder|adf\b)"
COLOR = r"(?:colou?r|cyan|magenta|yellow|blue|red\b|green|pink|orange|purple|violet|brown|layer|inks\b)"
NOT = r"(?:not|no longer|never|cannot|fail|refus|stopped|without|\w+nt\b)"
BOX = r"(?:box|bottle|bin\b|container|tank|reservoir|receptacle|cartridge|bucket|canister|hopper|bag\b|collector|compartment|tub\b)"
PRINT = r"(?:toner|ink|print|text|letter|words|writing|image|powder|picture|copies|character|figures|logo)"
MANY = r"(?:two|three|four|five|several|multiple|many|more than one|few|couple|bunch|handful|stack|pile|clump|wad|[2-9])"
VOCABULARY = {
    "fuser": fr"""
6 fus(?:er|ing|or)\b ;; 6 (?:fixing|fixation|fixer|heating|heater|heat) (?:unit|roll|element|assembly|station|lamp|sleeve|section|part|kit|drum|temp)
5 hot roll ;; 3 (?:thermal|hot) press ;; 2 (?:when|if|once) (?:\w+ )?(?:touch|bend|bent|fold|rub) ;; 5 (?:heats|melts|bakes|burns|fixes|presses) ~ (?:paper|page|sheet|toner|ink) ;; 2 (?:wrinkl|crinkl|creas|curl)
4 {PRINT} ~ {NOT} ~ (?:stick|fix|fuse|bond|bind|adher|hold|melt|bak|set\b|stay|dry|dries|attach|cling|burn|permanent|last) ;; 3 {NOT} (?:\w+ ){{0,3}}(?:fix|fused|bond|baked|melted|burnt? in|hot enough|warm enough|heat|stick|dry)
4 (?:rub|wip|brush|scrap|scratch|flak|peel|blow|smudg|smear|eras|crumbl)\w* ~ (?:off\b|away|out\b|from the|gone|disappear|vanish)
3 {PRINT} ~ (?:com|fall|fell|crumbl|lift|disappear|vanish)\w* (?:\w+ )?(?:off|away|from|when) ;; 3 (?:smudg|smear)
2 crumbl ;; 3 (?:lose|loses|losing) (?:\w+ ){{0,2}}{PRINT} ;; 3 (?:not|nt|never) (?:\w+ )?(?:attached|dry) ;; 2 (?:com|fall)\w* (?:straight |right )?off (?:on|when|if|the page|the paper|the sheet) ;; 3 (?:unfixed|unfused|baked)
3 {PRINT} ~ (?:wet\b|loose|damp|powdery|dusty|like dust|unfixed) ;; 2 (?:rub|wipe|wiping|touch|run my|fold) ;; 3 (?:black|dirty|dust|stain|{PRINT}) ~ (?:hands?\b|finger|sleeve|clothes|thumb|shirt|desk\b)""",
    "drum": fr"""
6 (?:drum|opc\b|photo ?-?(?:conduct|recept|sensit)|light.sensitive) ;; 6 (?:imaging|image) (?:unit|cylinder|cartridge|roll)
4 cylinder ;; 3 (?:repeat|recur|reappear|reoccur|again and again|over and over|time and again|periodic|again (?:below|further|lower))
3 {MARK} ~ (?:come back|comes back|coming back|return|again|every|each|always) ;; 4 echo ;; 3 (?:lower|further) down ;; 3 (?:rhythm|spaced)
4 (?:same|identical|recurring|repeating) (?:\w+ ){{0,3}}{MARK} ;; 3 one (?:every|per|each) (?:\w+ )?(?:turn|rotation|\d|few|couple)
3 (?:same|regular|equal|even|fixed|constant|identical) (?:\w+ )?(?:interval|distance|spac|gap|place|position) ;; 4 evenly spaced
3 every (?:\w+ ){{0,3}}(?:cm\b|centim|mm\b|millim|inch) ;; 3 (?:{MANY}|\d) times ~ {SHEET} ;; 2 {MARK} ;; 2 ghost
1 (?:down|along|across) (?:the|every|each) (?:\w+ )?(?:{SHEET}|length) ;; 2 top\W+(?:to|middle|and) (?:and )?bottom ;; 2 (?:gr[ea]y|black) (?:background|haze|veil|film|pages|all over) ;; 3 in a row ;; 2 (?:faded|pale|faint)""",
    "rollers": fr"""
5 intake ;; 4 separat\w* ~ {SHEET} ;; 4 (?:get|gets|tak\w*|refus\w*) (?:hold of )?(?:an?|the|any|no|in) (?:\w+ )?{SHEET} ;; 3 (?:cluster|clump)
6 (?:feed|pick|pull|grab|intake|take|separat|paper|rubber|grip|transport)\w*(?:[ -]?(?:up|in))?(?: \w+)? (?:roll|wheel|tyre|tire) ;; 4 (?:rollers?|rolls|wheels)\b ;; 5 (?:roll|wheel)\w* ~ (?:paper|sheet|slip|worn|smooth|bald|grip)
4 (?:pick|pull|grab|feed|draw|drag|suck|swallow|fetch|grip|hold of|tak|catch|gobbl|collect|chew|grasp|advanc)\w* ~ {SHEET}
4 {SHEET}s? ~ (?:pick|pull|grab|feed|fed\b|draw|suck|taken|go(?:es)? in|enter|slip|stuck|left|leave|stays? in)
4 {MANY} ~ (?:at once|at a time|together|in one go|same time|simultan|in one pass) ;; 3 {MANY} (?:\w+ )?(?:sheet|page|paper)
5 (?:double|multi|mis|multiple)[ -]?feed ;; 3 (?:nudg|push|shov|help)\w* ~ (?:{SHEET}|in\b) ;; 3 {SHEET} ~ (?:start moving|move|budge|skew|crooked|askew) ;; 3 (?:skip|miss)\w* (?:\w+ )?{SHEET} ;; 3 (?<!document )(?<!sheet )(?:feed|feeds|feeding|fed)\b ;; 2 (?:jam|by hand|manually|crumpl)
3 (?:load|add|insert|no|out of|missing|ask\w* for|want\w*|need more|refill) (?:more )?paper ;; 2 (?:tray|drawer|cassette|opttray) ;; 3 (?:tray|drawer|cassette|paper) ~ (?:empty|full\b|filled|loaded)""",
    "belt": fr"""
6 (?:belt|itb\b|transfer (?:unit|band|roll|film|assembly|module|kit|ribbon)) ;; 4 (?:split|hole|torn|tear|rip|crack)\w* ~ (?:band|loop|transfer)
4 (?:band|loop|ribbon|foil|film) ~ (?:inside|carr|torn|tear|rip|image|picture|transfer|crack|split|moves)
4 {COLOR} ~ (?:align|regist|shift|off\b|slip|gaps?\b|touch|beside|next to|line up|offset|displac|match|overlap|out of place|doubl|apart|on top|over each|moved|drift|separate)
4 {COLOR} ~ (?:wrong|different|another|same) (?:\w+ )?(?:place|position|spot) ;; 4 {COLOR} ~ (?:too far|too high|too low|left\b|right\b|sideways|higher|lower|sync)
4 (?:misalign|mis-align|misregist|registration|register\b|alignment) ;; 3 (?:3d|doubled|double (?:image|vision|contour|print)|seeing double)
3 {NOT} ~ (?:line up|lined up|aligned|on top of each|over each other|overlap) ;; 2 (?:blurr|fuzzy|out of focus|unsharp|newspaper)
4 {COLOR}\w* (?:\w+ )?(?:edge|shadow|rim\b|halo|fring|outline|border|ghost|contour) ;; 2 colou?r ;; 3 in colou?r ;; 3 (?:white|thin|small) gaps ;; 1 (?:torn|tear|ripped)""",
    "waste": fr"""
6 waste ;; 3 (?:overflow|spill|brim|leak) ;; 1 (?:full\b|emptied|empty) ;; 2 (?:get rid|leftover|dump|dispos|trash|rubbish|discard|dirt\b|catch)
6 (?:used|old|spent|leftover|left over|excess|residual|residue|surplus|remaining|discarded|unused|dirty|superfluous)[ -]?(?:\w+ )?(?:toner|powder|ink|dust)
4 (?:toner|powder|ink)\W+(?:\w+ )?(?:collect|{BOX}) ;; 4 (?:chang|replac|empt)\w* (?:\w+ )?{BOX} ;; 4 collect\w* ~ (?:toner|powder|{BOX}) ;; 3 (?:toner|powder) ~ (?:rest|left ?over|used)
4 {BOX} ~ (?:toner|powder|overflow|brim|spill|emptied) ;; 3 {BOX} ~ (?:full|empty) ;; 4 (?:empty|emptied|full) ~ {BOX}""",
    "hinge": fr"""
7 hinge ;; 3 (?:fall|drop|slam|crash|com|flop|bang|keeps)\w* ~ (?:down\b|shut\b|my hand|hands|finger|head)
5 {LID} ~ (?:stay|hold|fall|fell|drop|slam|crash|loose|wobb|crooked|hang|shut|clos|open|snap|broke|crack|lift|up\b|upright|prop|down\b|attached|swing|tilt|bent|flop|sag|remain|mounting)
4 (?:open|lift|prop|hold|swing|rais|joint|bracket|spring|leaned)\w* ~ {LID} ;; 2 (?:joint|bracket|pivot|swing|mounting|floppy|arm\b|tilt)
3 (?:lids?\b|flap|platen|(?:top|document|scanner|copier|glass|upper) (?:cover|lid|plate|flap|part|top)) ;; 2 (?:glass|scanner) ;; 3 (?:stay|hold|prop|keep|remain)\w* ~ (?:open\b|up\b|upright)""",
    "power": fr"""
4 (?:transformer|start button) ;; 7 (?:power (?:supply|unit|board|pack|module|brick|adapter|part|kit)|psu\b|mains) ;; 5 (?:come|came|bring|sign) (?:back )?(?:to|of) life
4 {NOT} ~ (?:turn|switch|power|start|boot|com|fire|go|wak)\w* (?:\w+ ){{0,3}}?(?:on|up)\b ;; 4 {NOT} (?:\w+ )?(?:boot|start\b|power|wake|turn on|switch on|react|respond) ;; 3 (?:turn|switch|cut|shut|go|goes)\w* (?:itself )?off
4 (?:switch|turn|power|push|press)\w* ~ (?:on\b|button|switch) ~ (?:nothing|not|no\b|black|dark|dead|\w+nt\b)
4 nothing ~ (?:switch|turn|power|button|press|plug) ;; 4 (?:dead\b|lifeless|unresponsive|died) ;; 3 (?:reaction|electricity|current\b|silent|cuts out|out of action|flicker|no (?:sound|noise)|off for good)
5 (?:no|any) (?:sign of |signs of )?(?:life|lights?\b|beep|power|electric|current|juice|reaction|response)
3 (?:screen|display|panel|light|led)\w* ~ (?:black|dark|blank|off\b|dead|nothing|out\b) ;; 3 (?:reboots|restarts) ;; 4 (?:stay|remain|black|dark|blank)\w* (?:\w+ )?(?:dark|black|off\b|blank|display|screen|panel)
3 (?:not|no) ~ (?:lamp|light|led)s?\b ;; 3 (?:trips|tripped|blows|blew) ;; 3 (?:switch|turn|power|plug)\w* (?:\w+ )?(?:on|in)\b
2 (?:lamp|crackl|click|socket|outlet|plug|cable|cord\b|electric|thunder|lightning|surge|power|fuse\b|fuses\b|bang\b|burnt|burning|smoke|spark|breaker)""",
    "fan": fr"""
7 (?:fans?\b|ventilator|blower|cooler|cooling|propeller|ventilat|blades?\b|turbine|impeller) ;; 5 (?:overheat|over-heat|over heat|temperature)
4 (?:too|so|very|really|boiling|burning|gets?|getting|runs?|running|extremely|red|scorching|piping|as) (?:\w+ )?(?:hot\b(?! roll)|warm\b)
3 (?:heats? (?:itself )?up|heating up|hot\b(?! (?:roll|enough))|cool) ;; 3 (?:vents?\b|air\b|airflow|grille?\b|draught|draft|exhaust)
4 (?<!no )(?:rattl|nois|racket|drone|droning|clatter|whistl|chirp|knock|thermal|humm|hums|buzz|whirr|squeal|grind|loud|roar|scream|screech|whin|howl|sounds?\b|squeak|vibrat|scrap\w* (?:from|against)|din\b)
3 (?:rotat|spinning|spins) ;; 2 (?:jet\b|aeroplane|airplane|aircraft|helicopter|hairdryer|hair dryer|vacuum|hoover)""",
}

# --- Options: phrases that name one, phrases that speak of its absence without naming it.
UNIT = r"(?: (?:unit|card|board|module|option|kit|modem|function|part|attachment|finisher|feature|machine|line|system))*"
OPTIONS = [
    ("tray", r"\b(?:second|2nd|extra|additional|added|another|lower|bottom|optional|add-?on|two|both|dual|double|twin|2|"
             r"expansion|further)(?: (?:optional|paper|sheet|standard|big|large|a3|a4|letter|input|\d+|sheets?))*[ -]"
             r"(?:tray|drawer|cassette|paper feed(?:er)?\b|feeder)s?" + UNIT
             + r"|\b(?:tray|drawer|cassette) (?:2|two|ii|option|extension)\b"),
    ("stapler", r"\bstapl\w*" + UNIT + r"|\bfinisher|\bfinishing" + UNIT),
    ("fax", r"(?<!by )(?<!via )(?<!per )\bfax(?:es|ing|ed)?\b(?! (?:me|us|back|number|no\b|it\b)|:? ?[+\d])" + UNIT),
    ("cabinet", r"\b(?:(?:base|printer|floor|under|storage|matching|own|copier) ?)*(?:cabinet|cupboard|pedestal|plinth|trolley)" + UNIT
                + r"|\bbase\b(?: unit)?"),
]
ABSENT = {
    "tray": r"\b(?:only|just|single|sole|one)(?:[ -](?:has|have|the|a|its|one|single|standard|normal|original|basic|main|paper|of))*[ -]"
            r"(?:tray|drawer|cassette)\b(?! (?:2|two))",
    "cabinet": r"\bon (?:top of )?(?:\w+ ){0,2}(?:desk|table|floor|shelf|counter|worktop|sideboard|bench|windowsill|desktop)\b",
}
HAVE = (r"(?:have|has|had|having|got|get|own|include|come with|came with|bought|buy|ordered|order|take|took|fitted|installed|equipped|"
        r"use|using|go for|went for|want|need|see|stand|standing|sit|sitting|on|with|mounted|placed|rest|resting|purchased?|add|added|a|an|the|any)")
FILL = r"(?:a|an|any|the|its|own|our|such|of|optional|extra|additional|that|this|kind|proper|separate|or|on|in|with|" + HAVE[3:]
NEG = r"(?:not|cannot|never|(?:do|does|did|ai|is|was|has|have|had|are|were|wo|ca)nt|havent)"
SEP = r"[\s:/\-]+"
NO = (fr"(?:\b(?:no|without|w/o|lacks?|lacking|minus|neither|nor|missing|excluding|except|removed|declined|skipped|returned|sold|passed on|against|"
      fr"do(?:ing)? without|apart from|sans|instead of|rather than)|\bnever(?: \w+)?|\b{NEG} (?:think|believe) (?:there is|theres|it has|we have)|such thing as"
      fr"|\b{NEG}(?: (?:actually|really|yet|currently|even|ever|been|come))*{SEP}{HAVE})")
NEG_BEFORE = re.compile(fr"(?:{NO}(?:{SEP}{FILL}){{0,5}}|\b{NEG}){SEP}$")
NEG_CHAIN = re.compile(fr"{NO}(?:{SEP}{FILL}){{0,4}}{SEP}(?:opt\w+[\s,/]+(?:and (?=opt)|(?:(?:or|nor|a|an|any|the)\s+)*))+$")
LINK = r"^\W*(?:(?:option|which|that|is|was|has|been|have|we|i|they|one|it|this|are|ours|itself|for|us|isnt|are)\W+){0,5}?"
STATUS = (r"(?:fitted|installed|there|present|attached|mounted|included|bought|ordered|have|got|connected|part of|available|"
          r"purchased|added|supplied|delivered|on it|on this|in it|under|underneath|own|used|get|with it|in place|built|something)")
NEG_AFTER = re.compile(LINK + fr"(?:(?:{NEG}|not)\s+(?:been |being |yet |actually |even )*{STATUS}|{NEG}\s*$|(?:slot|bay) (?:is )?empty|(?:no|none|nope|nah|less|n|not|n/a|missing|absent|removed|"
                       r"left out|left off|taken off|off|never|declined|refused|skipped|returned|sold|turned down|gave (?:back|away))\b(?!\s+(?:problem|issue|longer|trouble|\w+ing\b|work|pick|pull|feed)))")
POS_AFTER = re.compile(LINK + fr"(?:yes|y\b|{STATUS}|ok\b|too\b|as well|works|in\b|on\b)")

# --- Cues for the serial number and for the machine that is only mentioned.
SERIAL = r"serial|\bser\b|\bs ?/ ?n\b|\bsn\b|\bs\.n|\bsr\b|sticker|label|machine n|unit n|number on|\bs-no"
OTHER_NUMBER = (r"customer|client|account|acct|ticket|\bcase|order|invoice|\bref|contract|phone|\btel\b|\bcall|\bid\b|\bpo\b|zip|postcode|"
                r"copies|pages|prints|bought|since|purchase|quote|repair|member|\bdept|room|counter|request|\brma\b|\bcost|euro|eur\b")
OTHER_BEFORE = re.compile(r"(?:\balso\b|\bother\b|\banother\b|\bunlike|\bnot (?:the|our|on)\b|\bbesides?\b|next to|\bthan\b|\bas well as|\bapart from|"
                          r"\bsecond (?:machine|printer|copier|one)|\bused to|\bold\b|\bprevious|\breplaced|\bwhile\b|\bwhereas|\btoo\b|\bneighbou?r)"
                          r"[^.;!?]{0,30}$")
OTHER_AFTER = re.compile(r"\b(?:works|working|fine|ok|okay|good|well|perfect\w*|without (?:any )?(?:problem|trouble|issue)\w*|quiet|healthy|too|"
                         r"no (?:problem|trouble|issue|complaint|fault)\w*|not affected|unaffected|behaves|not (?:the|this) one|clean|alright|happy)\b")
PART_FINE = re.compile(r"\b(?:already (?:been )?(?:replaced|changed|renewed|swapped|cleaned|checked)|(?:replaced|changed|renewed|swapped|new)\b.*"
                       r"\b(?:already|recently|last|ago)\b|(?:was|were|been|is|are|looks?|seems?|still) (?:just |only )?(?:fine|ok|okay|good|new|"
                       r"renewed)\b(?! (?:until|except|but))|isnt the|not the|nothing wrong|no problem)")

def compile_vocabulary():
    """Expand the shorthand above into (weight, regex) pairs per job."""
    table = {}
    for job, lines in VOCABULARY.items():
        pairs = (entry.split(" ", 1) for entry in re.split(r"\s*(?:;;|\n)\s*", lines.strip()))
        table[job] = [(float(w), re.compile(r"\b" + p.replace(" ~ ", r"[^.;!?]{0,45}?\b"))) for w, p in pairs]
    return table

WORDS = compile_vocabulary()
NAME = re.compile(r"(?<![a-z0-9])([a-z]{2,14})[\s\-_./]*(\d{1,3})(?!\d)([a-z]?)(?![a-z0-9])(?:[ \-]([sx])(?![a-z0-9/]| ?/))?")
NUMBER = re.compile(r"(?<!\d)(?:\d{2,3}[ .,\-]\d{3}|\d{4,8})(?!\d)")
INDEX = {}

def index_of(catalog):
    """Names grouped by their number and suffix, e.g. '5s' -> [('letun', machine), ...]."""
    if id(catalog) not in INDEX:
        table = {}
        for machine in catalog["machines"]:
            for field in ("name", "sold_as", "plate"):
                letters, number = re.match(r"([a-z]+)[\s\-]*(.*)", machine[field].lower()).groups()
                table.setdefault(number.replace(" ", ""), []).append((letters, machine))
        INDEX[id(catalog)] = (catalog, table)
    return INDEX[id(catalog)][1]

def distance(a, b):
    """Edit distance in which a swap of two neighbouring letters counts as one."""
    rows = [list(range(len(b) + 1))]
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            best = min(rows[-1][j] + 1, row[-1] + 1, rows[-1][j - 1] + (x != y))
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                best = min(best, rows[-2][j - 2] + 1)
            row.append(best)
        rows.append(row)
    return rows[-1][-1]

def likeness(word, letters):
    """1 for the same letters, less for a swap, less again for other slips, 0 for a stranger."""
    if word == letters:
        return 1.0
    if abs(len(word) - len(letters)) > 2:
        return 0.0
    if sorted(word) == sorted(letters) and distance(word, letters) == 1:
        return 0.9
    if len(letters) < 4:
        return 0.0
    return {1: 0.7, 2: 0.4 if len(letters) > 5 else 0.2}.get(distance(word, letters), 0.0)

def find_mentions(catalog, text):
    """All (start, end, likeness, machine) for machine names in the text."""
    table, found = index_of(catalog), []
    for m in NAME.finditer(text):
        word, digits, suffix, apart = m.groups()
        numbers = [(digits + suffix, 1.0, m.end(3)), (digits + (apart or "?"), 1.01, m.end()),
                   (digits, 0.5 if suffix else 0, m.end(3))]
        options = [(likeness(word, letters) * trust, end, machine) for number, trust, end in numbers
                   for letters, machine in table.get(number, ())]
        score, end, machine = max(options, key=lambda o: o[0], default=(0, 0, None))
        if score >= 0.2:
            found.append((m.start(), end, score, machine))
    if found:
        return found
    tokens = set(re.findall(r"[a-z0-9]+", text))
    for m in re.finditer(r"[a-z]{4,}", text):  # the number stands elsewhere, or is missing
        for number, names in table.items():
            for letters, machine in names:
                if len(letters) > 3 and likeness(m.group(), letters) >= 0.7:
                    found.append((m.start(), m.end(), 0.2 * likeness(m.group(), letters) + 0.3 * (number in tokens), machine))
    return found

def find_serial(text, mentions):
    """The number that looks most like a serial: five digits, near the right words."""
    for start, end, _, _ in mentions:
        text = text[:start] + "~" * (end - start) + text[end:]
    best, previous = (-99, None, 0), 0
    numbers = list(NUMBER.finditer(text))
    for i, m in enumerate(numbers):
        value = int(re.sub(r"\D", "", m.group()))
        score = 3 if 10000 <= value <= 99999 else -1 if 1950 <= value <= 2035 else 0
        before = re.findall(fr"({SERIAL})|({OTHER_NUMBER})", text[max(previous, m.start() - 45):m.start()])
        limit = numbers[i + 1].start() if i + 1 < len(numbers) else len(text)
        after = re.findall(fr"({SERIAL})|({OTHER_NUMBER})", re.split(r"[.;!?\n]", text[m.end():min(limit, m.end() + 25)])[0])
        cue = before[-1] if before else after[0] if after else None
        if cue:
            score += 4 if cue[0] else -4
        if score > best[0]:
            best = (score, value, m.start())
        previous = m.end()
    return best[1], best[2]

def pick_machine(mentions, text, serial, place):
    """The machine in trouble: not the one said to work, rather the one beside the serial."""
    totals = {}
    for i, (start, end, score, machine) in enumerate(mentions):
        left = max([m[1] for m in mentions if m[1] <= start], default=0)
        right = min([m[0] for m in mentions if m[0] >= end], default=len(text))
        value = 4 * score - 0.1 * i
        value -= 2 * bool(OTHER_BEFORE.search(text[left:start]))
        value -= 2 * bool(OTHER_AFTER.search(re.split(r"[.;!?\n]", text[end:right])[0]))
        if serial is not None:
            value += 1.5 * (end <= place <= min(right, end + 60)) + 1.0 * (left <= place < start and start - place < 40)
            value -= 1.5 * (serial < machine["revisions"][0]["first_serial"])
        known = totals.get(id(machine))
        totals[id(machine)] = (value + (max(known[0], 0) * 0.2 if known else 0), machine)
    return max(totals.values(), key=lambda t: t[0], default=(0, None))[1]

def without_others(text, mentions, chosen):
    """Drop sentences, and parts of mixed sentences, that only speak of another machine."""
    ours = [m[0] for m in mentions if m[3] is chosen]
    others = [m[0] for m in mentions if m[3] is not chosen]
    kept = []
    for sentence in re.finditer(r"[^.;!?\n]+[.;!?\n]*", text):
        inside = lambda places, part, base=0: any(base + part.start() <= p < base + part.end() for p in places)
        if not inside(others, sentence):
            kept.append(sentence.group())
        elif inside(ours, sentence):
            parts = re.finditer(r".+?(?:,|\bbut\b|\bwhile\b|$)", sentence.group(), re.S)
            kept += [p.group() for p in parts if not inside(others, p, sentence.start())]
    return " ".join(kept)

def read_options(text):
    """Which options are fitted, and the text with the option phrases replaced by marks."""
    score = {}
    for option, phrase in ABSENT.items():
        if re.search(phrase, text):
            score[option] = -0.6
    text = re.sub(r"\b(a|no|the|its|own|with|without|printer|floor|matching) stand\b", r"\1 cabinet", text)
    text = text.replace("[ ]", ". no ").replace("[]", ". no ").replace("[x]", ". with ")
    for option, phrase in OPTIONS:
        text = re.sub(phrase, f" opt{option} ", text)
    text = re.sub(r"[ \t]+", " ", re.sub(r"(\bopt\w+) *\?", r"\1 :", text))
    for m in re.finditer(r"\bopt(tray|stapler|fax|cabinet)\b", text):
        before = re.split(r"[.;!?\n]|\bbut\b", text[:m.start()])[-1]
        after = re.split(r"[.;!?\n]|\bbut\b|\bopt(?:tray|stapler|fax|cabinet)\b", text[m.end():])[0]
        if NEG_BEFORE.search(before) or NEG_AFTER.search(after):
            value = -1
        elif POS_AFTER.search(after):
            value = 1
        else:
            value = -1 if NEG_CHAIN.search(before) else 0.7
        score[m.group(1)] = score.get(m.group(1), 0) + value
    return {option for option, value in score.items() if value > 0}, text

def job_scores(text):
    """How strongly the text speaks for each job; parts said to be new or fine count little."""
    scores = dict.fromkeys(WORDS, 0.0)
    for job, patterns in WORDS.items():
        for weight, pattern in patterns:
            best = 0.0
            for m in pattern.finditer(text):
                start = max(text.rfind(c, 0, m.start()) for c in ".;!?,\n") + 1
                clause = re.split(r"[.;!?,\n]|\bbut\b", text[start:m.end() + 40])[0]
                best = max(best, weight * (0.2 if PART_FINE.search(clause) else 1.0))
            scores[job] += best
    return scores

def solve(catalog, message):
    """The kit for the message; always gives an answer, the best guess where parts are unclear."""
    text = re.sub("[\u2018\u2019`]", "'", message.lower()).replace("\u2013", "-").replace("\u2014", " - ")
    text = re.sub(r"(?<=\d)([sx]?)'s\b|'", r"\1", text)
    mentions = find_mentions(catalog, text)
    serial, place = find_serial(text, mentions)
    machine = pick_machine(mentions, text, serial, place) or catalog["machines"][0]
    revisions = machine["revisions"]
    fitting = [r for r in revisions if serial is not None and r["first_serial"] <= serial]
    revision = fitting[-1] if fitting else revisions[0] if serial is not None else revisions[-1]
    for start, end, _, _ in mentions:  # names must not be read as words of the trouble
        text = text[:start] + "_" * (end - start) + text[end:]
    fitted, own = read_options(without_others(text, mentions, machine))
    scores, whole = job_scores(own), job_scores(read_options(text)[1])
    job = max(scores, key=lambda j: scores[j] + 0.1 * whole[j])
    kit = revision["kits"][job]
    for exception in machine["exceptions"]:
        if exception["job"] == job and exception["option"] in fitted:
            kit = exception["kit"]
    return catalog["withdrawn"].get(kit, kit)

def main(catalog, requests, out):
    catalog = json.loads(Path(catalog).read_text())
    requests = [json.loads(line) for line in Path(requests).read_text().splitlines()]
    answers = {r["id"]: solve(catalog, r["message"]) for r in requests}
    with Path(out).open("x") as file:  # "x" refuses to overwrite
        json.dump(answers, file, indent=1)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
