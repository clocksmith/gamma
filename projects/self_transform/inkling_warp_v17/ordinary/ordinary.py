"""Owner feedback classifier. The only runtime dependency is Python's standard library.

Each family returns two Boolean decisions. A match with words() starts and
ends at a word boundary. Use bounded gaps for local context and clauses()
to keep evidence and exceptions near each other.
"""
import re
import unicodedata


def words(text, pattern):
    return re.search(r"(?<!\w)(?:" + pattern + r")(?!\w)", text) is not None


def clauses(text):
    return [s.strip(" ,") for s in re.split(r"[.!?;]+|,? (?:but|whereas|however) ", text)
            if s.strip(" ,")]


def normalize(text):
    text = unicodedata.normalize("NFKC", text).translate(str.maketrans(
        {"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": ", ", "‑": "-"}))
    return " ".join(text.split())


def bugs(t):
    """Evidence of previously working behavior and a usable way to trigger the bug."""
    prior = words(t,
        r"regress(?:ion|ed)|used to (?!fail|crash|break|hang|be broken)\w+|"
        r"(?:worked|fine|correct|safe|normal|properly|reliable|perfect)[^.;]{0,25}(?:for years|until|before|"
        r"last week|yesterday)|"
        r"(?:without (?:any |a )?(?:issues?|errors?|trouble|problem|hitch)|(?:i|we) (?:have |"
        r"had )?(?:been )?\w+ing [^.;]{0,28} for (?:weeks|months|years))[^.;]{0,45}[., ]+now|"
        r"(?:last (?:week|month|year|night)|earlier|yesterday|in the (?:old|previous|earlier|last) (?:release|"
        r"build|version))[^.;]{0,75}(?:[.,] (?:and |but )?(?:now|today)|exactly as expected|as usual)|"
        r"no longer|not any ?more|stopped (?:working|showing|saving|opening|accepting)|"
        r"(?:worked|working|was fine|just fine|worked fine|went through|never happened|without (?:a )?(?:problem|"
        r"issue|error)|no (?:trouble|problems?|errors?|issues?))"
        r"[^.;]{0,54}(?:before|until|in |on |last |earlier|previously|prior|now)|"
        r"(?:before|until|previous(?:ly)?|earlier|prior|older|old|former|last|yesterday|back in|in version)"
        r"[^.;]{0,75}(?:could|able to|only|normally|properly|correctly|worked|fine|without|successfully|intact|"
        r"never|always|perfectly)|"
        r"(?:i|we) could (?!not|never|reproduce|see|hear|trigger|cause|make it|only)\w+|"
        r"(?:again|back|returned)[^.;]{0,45}(?:fixed|gone|resolved|releases|versions)|"
        r"(?:fixed|gone|resolved|disappeared)[^.;]{0,60}(?:again|back|returned|releases|versions)|"
        r"(?:without (?:any )?(?:trouble|problems?|issues?)|intact|fine|correctly|worked|normally|properly|"
        r"succeeded|successfully|perfectly) "
        r"(?:last|yesterday|in|on|with|for|before|until|when|as recently)|"
        r"(?:always|every time|each time|never|used to|normally|regularly)[^.;]{0,55}(?:before|until)|"
        r"(?:same|identical)[^.;]{0,30}(?:kept|gave|worked|succeeded|fine)|"
        r"(?:last|previous|earlier|old) (?:version|release|build)[^.;]{0,80}[. ,]+now")
    no_baseline = words(t,
        r"none of us used|as (?:long|far) as (?:i|we) can remember|same (?:bug|problem|failure) (?:before|"
        r"in the (?:last|old))|not a regression|never (?:really |actually )?(?:used|tried|printed|did|tested|"
        r"opened|ran|saw it work)|"
        r"(?:don't|don’t|can't|cannot|not|no one|nobody) (?:know|remember|recall|sure|certain|say|knew) (?:if|"
        r"whether|how)|"
        r"(?:first time|first day|just joined|new here|ever since i (?:started|joined))|"
        r"always (?:happened|seen|been|failed|done this|crashed)|as (?:it did )?in the beta|has never worked")
    a = prior and not no_baseline

    uncertain = words(t,
        r"random(?:ly)?|unpredictabl\w*|intermittent\w*|occasionally|at odd times|every (?:so often|now and then)|"
        r"(?:(?:no ?one|nobody|never|not|can't|couldn't|cannot|don't|unable to|haven't|hasn't|yet to) [^.;]{0,32}"
        r"(?:reproduc\w*|trigger\w*|provok\w*|repeat\w*|force|narrow\w*|pin down|work out|tell (?:what|when|how)|"
        r"figure out|know\w* (?:how|what|when)))|"
        r"no (?:clear |reliable |known |consistent |obvious )?(?:pattern|steps|trigger|way to|recipe)|"
        r"(?:sometimes|once in a while|some (?:of the|messages|bookings|files|days|users|people))")
    steps = words(t,
        r"when(?:ever)? (?!it (?:happen|fail)|this (?:started|began)|or how|exactly)\w+|every time|each time|"
        r"as soon as|only (?:if|after|when|on|with)|"
        r"(?:if|once) (?:i|we|you|they|the|a|any)|while \w+ing|on (?:a |the )?\w+ing|"
        r"(?:before|after) (?!upgrad|updat|installing the (?:latest|new)|switching to the (?:new|latest))\w+ing|"
        r"(?:then|twice|and back|repeat(?:able)?|consistently|reproducible|steps to|same steps|to (?:see|"
        r"reproduce|trigger) (?:it|this))|"
        r"(?:open|select|pick|switch|type|paste|enter|press|hit|click|tap|drag|drop|save|load|close|choose|turn|"
        r"set|try|create|insert|send|undo|copy|print|add|start|launch|run|enable|disable|scroll|right-click|"
        r"change|resize|import|export|remove|edit|delete|upload|focus|hold|navigate|go to|double-click|use|leave|"
        r"clear|uncheck|check|attach|play|connect|move|toggle|put|sign in|log in|follow|fill|pull|push|mark|"
        r"reopen|download|restart|rename|share|sort|search|filter|submit|refresh|return to|tick|show|hide|dock|"
        r"rotate|swipe|record|duplicate|forward|reply) (?:[^.;]{1,70})(?:and|then|,|\.|now|causes?|produces?)|"
        r"(?:open|reopen|past|print|typ|click|send|choos|hitt|dragg|dropp|press|select|edit|add|chang|scroll|"
        r"switch|duplicat|attach|sav|insert|load|upload|download|remov|delet|import|export|runn|start|launch|"
        r"copy|mov|renam|resiz|us|play|turn|sett|sign|logg|forward|reply|visit|shar|swip|toggl|sort|filter|mark|"
        r"merg|link|follow|submitt|rotat|highlight|hold|hid|refresh|zoom|search|creat|clos|fill|build|draw|view|"
        r"splitt|lock|unlock|check|collaps|expand|connect|pinn|join|mak|cutt|uncheck|clon|return|double-click|"
        r"writ|apply|interrupt|enter|resum|cancel|record|replac|combin|formatt|cast|extract|dock|touch|trigger|"
        r"restart|encod|approv|pair|stopp|rearrang)ing"
        r" (?!the thread|the issue|the problem|the bug|this issue|the app lately|the app recently)\w+")
    vague = words(t,
        r"seems? (?:flaky|off|unreliable|worse|broken)|nothing (?:specific|concrete)|no details|vague|"
        r"not sure (?:what|how)|don't know (?:what|how)|can't (?:say|tell) (?:what|how)|no idea (?:what|how)|"
        r"not sure how to|without (?:doing|any) anything")
    return a, steps and not (uncertain or vague)


def patches(t):
    """User-observable application change and a new or revised automated check."""
    test = (
        r"tests?|test\b|test[- ]cases?|checks? (?:in|to) (?:the )?(?:suite|ci)|assertions?|asserts?|"
        r"regression (?:check|case|spec)|specs?|"
            r"snapshots?|screenshots?|visual baseline|golden (?:file|image)|"
            r"(?:automatic|automated) (?:checks?|coverage|cases?|suite|verification)|coverage|"
            r"(?:unit|integration|browser|end.to.end|e2e|automated|smoke|ci) (?:suite|scenario|checks?|specs?|cases?)|"
            r"(?:test|import|[\w-]+ test) suite|expected output|expectation|test cases?")
    changed = (r"added|adds?|introduce\w*|includ\w*|new|fresh|wrote|written|writes|"
               r"updated?|updates|adjusted?|revised?|changed?|extended?|expands?|expanded|"
               r"created?|now|covers?|checks?|verif\w*|fail if|guard\w*|ensures?|compares?|assert\w*|with")
    untouched = (r"(?:still|already|continue to) (?:pass\w*|green|run|succeed)|"
                 r"(?:unchanged|untouched|as before|as they were|same (?:set of )?(?:assertions?|tests?|checks?)|"
                 r"no (?:new |additional |extra |automated |changes? to (?:the )?)?(?:tests?|coverage|checks?|assertions?|"
                 r"specs?|snapshots?)|"
                 r"no changes? to (?:the )?(?:suite|test)|(?:didn't|did not|haven't|without|won't) (?:add\w*|chang\w*|"
                 r"touch\w*|updat\w*|writ\w*)|"
                 r"another (?:patch|day|change)|next (?:patch|change)|for later|to follow|follow.up|later patch|"
                 r"(?:plan\w*|intend\w*|need) to (?:add|write)|by hand|manual(?:ly)?|human (?:reviewer|tester)|"
                 r"(?:moved|renamed|deleted|dropped|removed|disabled) (?:the |a |an )?(?:old |existing )?(?:tests?|specs?|"
                 r"suite))")
    b = False
    feature = False
    for s in clauses(t):
        auto = words(s, test)
        if auto and not words(s, untouched) and words(s, changed):
            if not words(s,
                r"test (?:runner|infrastructure|server|framework|harness|environment)|ci (?:runner|job|machine)|"
                r"test fixtures? only") or words(s, r"new (?:assertion|test)|added an assertion"):
                b = True
        # In a mixed sentence, references to product behavior *inside* the
        # description of a test don't count as product changes.
        main = re.split(r"\b(?:" + test + r")\b", s, maxsplit=1)[0]
        if words(main,
            r"private (?:class|method|helper|function|variable)|refactor\w*|dependency|dependencies|internally|"
            r"internal\b|behind the scenes|formatting|log statements?|build system|developer guide|dev tools?|"
            r"architecture|benchmark\w*|fixture\w*|test.only|ci|build (?:script|pipeline)|debug log|internals?|"
            r"lint\w*|comments?|readme|documentation|changelog|test runner|developer docs"):
            continue
        if words(main,
            r"already|(?:no|without|same|existing|unchanged) (?:new |visible |functional |user.visible |"
            r"production )?(?:features?|changes?|behavior|behaviour|code|difference)|only (?:the )?tests?|"
            r"not (?:the )?(?:app|code|feature)|always (?:done|worked)|behaves? (?:exactly )?as before"):
            continue
        # Strip isolated wrappers like "Added a new browser" before "test".
        if auto and words(main,
            r"^(?:i |we |the patch )?(?:also )?(?:add\w*|introduc\w*|wrot\w*|includ\w*|updat\w*|chang\w*|adjust\w*|"
            r"extend\w*|creat\w*|rewr\w*)? ?(?:a |the |an )?(?:new |existing |regression |automated |browser |unit |"
            r"integration |end.to.end |smoke |visual |import |export |e2e |extra |small )*$"):
            continue
        if words(main,
            r"now (?!run|test|check|fail|assert|pass|verif|compare|try|expect|guard|cover|use the same)\w+|"
            r"no longer|finally|instead of|rather than|"
            r"(?:added?|adds|introduced?|offers?|gets?|provides?|removed?|renamed?|replaced?|changed?|updated?|"
            r"adjusted?|moved?|switched?|fixed|new|gone|hid\w*|show\w*|displays?|allow\w*|exposes?|users? can|"
            r"people can|can now|stops?|prevents?|retains?|keeps?|preserves?|prints?|asks?|opens?|restores?|lets?|"
            r"defaults?)"
            r"\b[^.;]{0,66}\w"):
            feature = True
        if words(main,
            r"\b(?:app|interface|dialog|customer|users?|people|visitors|toolbar|menu|form|sidebar|page|screen|button|"
            r"label|window|output|visible|message|view|shortcut|export|settings|option|default|editor|warning|list|"
            r"display|layout|player|file|command|search|theme|icon|title|links?|badge|filter|banner|prompt|users?)\b") and words(main, r"now|instead|renam\w*|fix\w*|change\w*|no longer|different|shows?|appears?|made|disappears?|replaces?|available"):
            feature = True
    internal = words(t,
        r"(?:unchanged|no (?:user.visible |functional |production |visible |app )?changes?|tests? only|test.only|"
        r"already worked|existing behavio[u]?r|same (?:code|behavio[u]?r)|"
                     r"refactor\w*|internals?|ci|build (?:cache|runner|script)|dependency|dependencies|changelog|readme|"
                     r"documentation|comments?|cleanup|clean.up|fixtures?|developer tools?)")
    a = feature or (not words(t, test) and not internal and not words(t, r"by hand|checked (?:it|this) locally|manual(?:ly)?"))
    if words(t,
        r"(?:no|without any) (?:user.facing|observable|visible|behavio[u]?r|production|feature|functional|"
        r"application) changes?|behavio[u]?r (?:is |stays? |remains? )?(?:exactly |the )*(?:same|unchanged)|"
        r"no change (?:in|to) (?:what (?:users?|people)|how (?:the|it))|no (?:change to )?(?:customer|"
        r"user).visible difference"):
        a = False
    return a, b


def retests(t):
    """Successful human verification of the fix, and who did the checking."""
    failure = words(t,
        r"(?:still|continues? to) (?!works|working|correct|intact|fixed|no longer|there after|"
        r"has the [\w ]+ intact)\w+|"
        r"same (?:problem|error|bug|failure|crash|glitch|issue|wrong|symptom)|"
        r"did(?:n't| not) (?:work|fix|help|solve|pass|change)|(?:fails|unsuccessful|persists?|unchanged|"
        r"as broken|just as bad|remains? (?:broken|wrong|missing))|"
        r"(?:is|was|went|turned out) (?:missing|wrong|blank|empty|broken|upside down)|(?:crashed|froze|"
        r"disappeared|happened) (?:again|just|as before|on the)|"
        r"could(?:n't| not) (?:try|test|check|verify|confirm|install)|never (?:tried|checked|opened)|does(?:n't|"
        r" not) work")
    pending = words(t,
        r"tomorrow|waiting for (?:the |a |an |their |my )?(?:new |fresh |next |corrected |test |"
        r"replacement )?(?:release|build|version|update|binary|installer|patch|package)|next (?:week|month|"
        r"morning)|in the morning|haven't|hasn't|not yet|not (?:been )?tried|"
        r"(?:waiting|planning|agreed|plans?|hope\w*|intends?|promised|going|yet|need\w*) to (?:try|run|look|"
        r"check|test|verify|retest|install|confirm|give|open)|"
        r"(?:will|'ll) (?:try|test|look|run|check|verify|confirm|install|open)|"
        r"(?:looks?|sounds?|seems?|think|believe) (?:good|right|like|correct|promising|fine|it|the fix)|"
        r"should (?:fix|stop|work|prevent|solve)|"
        r"no further|no (?:more )?(?:word|mail|complaints|reports|reply|response|feedback)|"
        r"nobody has|no.one (?:has |had )?(?:tried|tested|ran|checked|opened|verified)|"
        r"(?:no|without|don't have|doesn't have|didn't have|neither)[^.;]{0,60}(?:handy|at home|available|"
        r"to (?:try|check|test))|"
        r"but (?:the|that|it|this) (?:problem|bug|issue|wasn't|isn't|was with)|only (?:confirmed|tested|verified|"
        r"checked) (?:that )?(?:it|the (?:app|build|package)) (?:starts|opens|launches)")
    automatic = words(t,
        r"automated|automatic(?:ally)?|robot|test suite|nightly|\bci\b|bot|continuous integration|"
        r"regression test|unit test|pipeline|turned green|build (?:is|went) green")
    human = words(t,
        r"i|we|himself|herself|themselves|manually|by hand|tester\w*|reporter\w*|colleague\w*|customer\w*|users?|"
        r"designer\w*|qa|maintainer\w*|teammate\w*|author\w*|engineer\w*|developer\w*|someone|support")
    action = words(t,
        r"tried|retested?|tested|checked|verified|confirmed|repeated|replayed|ran|installed|opened|loaded|used|"
        r"saw|got|worked|works|correct(?:ly)?|succeeded|successful\w*|passed|fixed|resolved|gone|now|this time|"
        r"as expected|no longer|as intended|without (?:a|any)|went through|back to normal|as hoped|"
        r"didn't (?:crash|happen|recur)|couldn't reproduce|able to|managed to|shows? up|behaves?|happy|right|"
        r"fine|reported|reports|says|said|stayed|kept|came back|again")
    exercise = words(t,
        r"(?:ran|tried|tested|used|opened|loaded|installed|verified|confirmed|replayed|repeated|checked|retested|"
        r"recreated|followed) (?:the |it|my |her |his |this |our |their |that |last |an? |again|itself|"
        r"personally|by hand|manually|on |with )\w*")
    result = words(t,
        r"no longer|without (?:an? |any )?(?:issue|error|trouble|problem|crash|warning)|as expected|worked|works|"
        r"fine|correct\w*|success\w*|gone|back to normal|could(?:n't| not) (?:reproduce|trigger|make it)|"
        r"did(?:n't| not) (?:crash|happen|recur|appear|fail)|no (?:more |sign of )?(?:error|crash|problem|"
        r"trouble|issue)|instead of|now (?:shows?|work\w*|appear\w*|display\w*|opens?|prints?|runs?|loads?)")
    failed_run = words(t,
        r"(?:bug|crash|issue|error|problem|symptom) (?:is |was |has )?(?:back|remains?|reappeared|persists?|"
        r"returned|again)|(?:reproduced|recreated) (?:the )?(?:same |original )?(?:bug|problem|error|"
        r"crash) (?:on|with|in) (?:the )?(?:new|patched|fixed)|(?:attempt|try|test) failed|failed again|"
        r"is (?:still )?broken|just (?:as|like) before")
    machine_only = automatic and (not human or words(t,
        r"(?:ran|added|wrote) (?:the |an? |our |my )?(?:automated|test|regression|unit|nightly)|(?:bot|suite|"
        r"test|pipeline|ci) (?:says|reported|ran|passed|got|found|confirmed|replayed|verified)|only (?:the |"
        r"an? )?(?:test|suite|bot|ci|automation)")) and not words(t, r"by hand|manually|personally")
    b = (action or exercise) and not (failed_run or machine_only or (failure and not result) or (pending and not (exercise and result)))
    if words(t,
        r"(?:approved|reviewed|read) (?:the |my |our )?(?:code|change|patch|diff|pull request)|review (?:looks|"
        r"went)|merged") and not words(t, r"opened|retested|installed|ran|tried|verified|tested|confirmed"):
        b = False
    external = words(t,
        r"(?:reporter|customer|client|submitter|tester|qa|support|colleague|coworker|co-worker|teammate|"
        r"team.mate|maintainer|reviewer|user|designer|volunteer|operator|issue owner|original poster|requester|"
        r"friend|another (?:member|developer|engineer|person)|someone else|someone (?:from|on)|anyone else|"
        r"person who (?:filed|reported|found|raised|submitted)|someone who (?:didn't|did not)|independent\w*)s?|"
        r"(?:she|he|they) (?:tried|tested|verified|checked|ran|confirmed|installed|opened|retested)|"
        r"(?:my|our|i (?:fixed|patched|changed|wrote|made)) [^.;]{0,30}(?:build|fix|patch|version|binary|"
        r"branch) (?:for|to|with|was tested by|was tried by)")
    same = words(t,
        r"(?:author|patch writer|person who (?:wrote|made|fixed)|developer who|programmer who|coder who|i wrote|"
        r"i made the (?:change|fix)|my own|me|i) [^.;]{0,36}(?:tested|opened|retested|checked|confirmed|verified|"
        r"tried|ran|testing|try|install\w*)|(?:watched|saw) me|my (?:patch|modified|revised)\b[^.]*\. i|(?:who|"
        r"that) (?:also )?(?:fixed|wrote|made|implemented) (?:it|the fix|the patch|the change)")
    other_actor = words(t,
        r"(?:reporter|tester|qa|user|customer|reviewer|designer|maintainer|colleague|teammate|client|submitter|"
        r"support|issue owner)s? (?:herself |himself |personally |has |then |also )?(?:confirmed|tested|checked|"
        r"tried|ran|retested|installed|verified|opened|reports?|says?)")
    # Distinguish a second person's retest from a second person watching the author.
    distinct = words(t,
        r"i (?:originally )?(?:filed|reported|submitted|raised) (?:this|the)|(?:they|she|he|you) (?:sent|gave|"
        r"fixed|patched|wrote|supplied|built)|(?:i|we) [^.;]{0,38}(?:your|his|her|their|someone else's|"
        r"a colleague's|another developer's) (?:new |replacement |updated |fixed |patched )?(?:build|fix|patch|"
        r"binary|version|change|installer|release)|i (?:didn't|did not|never) (?:write|make|touch|work on)|"
        r"not (?:the )?(?:author|developer|programmer)|had (?:nothing|no part) to do with|had no (?:part|role|"
        r"hand)|not involved|who (?:wasn't|didn't|did not|was not) (?:involved|write|work|make|change|touch)|"
        r"sent [^.;]{0,20}(?:my|our) (?:build|fix|version|patch)|(?:someone|person|developer|engineer|member|"
        r"editor) (?:outside|unconnected|other than|from another)|(?:somebody|someone) else|independently")
    observed = words(t,
        r"(?:watched|saw|observed) (?:me|the (?:author|developer|coder)|him|her)|(?:author|"
        r"developer) (?:demonstrated|showed)|(?:checked|tested|tried) (?:it |the [\w -]+ )?(?:myself|by myself)")
    a = b and (distinct or other_actor or (external and not (same or observed)))
    return a, b


def photographs(original):
    """Look at each named person's role in making or appearing in a picture."""
    t = original.lower()
    stop = set(("a an the here on outside inside behind during at this that our my in i we it they she he us his her their "
                "its one two three no nobody someone everyone every who while when where as from after before among later "
                "there with near next right left front back beside across through below above between over for and or "
                "photograph photo photographed photographer picture portrait print camera postcard snapshot negative image "
                "view album archive archives collection studio museum library press news paper newspaper club team company "
                "according only neither first last long although but uncle aunt cousin father mother brother sister grandfather "
                "grandmother coach doctor captain mayor mr mrs miss ms dr professor judge king queen local family "
                "look written labelled labeled shown seated standing taken unidentified unknown donated "
                "gift credit credited by signed found made dated unsigned uncredited named courtesy nearby around right left every another sitting standing source caption says taken from no neither old group seen out just under over looking not taken these although now all thanks third two fourth date could might man woman people boy girl child last name year children unknown somebody several aunt private early each credit city village dad mom mum grandpa grandad grandma post school only archive town back notes photographer writer newspaper local credit officially").split())
    a = b = False
    for match in re.finditer(r"\b[A-ZÀ-Þ][a-zà-ÿ]+(?:[-'][A-Z][a-z]+)?\b", original):
        if match[0].lower() in stop:
            continue
        prev = re.search(r"([A-Z][a-z]+) $", original[:match.start()])
        if prev and prev[1].lower() not in stop:
            continue
        l = re.split(r"[.;!?]", t[:match.start()])[-1]
        r = re.sub(r"^(?: [A-Z][a-z]+){1,2}\b", "", original[match.end():]).lower()
        if re.match(
            r" (?:press|studio|studios|company|co|ltd|newspaper|gazette|times|news|gallery|library|museum|school|"
            r"hall|market|park|street|avenue|road|bridge|square|river|bay|station|hotel|railway|theatre|theater|"
            r"house|mill|works|college|shop|cafe|club|church|factory)\b", t[match.end():]):
            continue
        if re.search(
            r"(?:might have been taken by|may have been taken by|possibly taken by|possibly by|"
            r"tentatively credited to|attributed to|thought to be by|believed to be|might be by|"
            r"possibly photographer|perhaps by|unconfirmed|could be|may be|might be|maybe|perhaps|probably|possibly|"
            r"suspect|guess|allegedly|looks like|thought to be|tentatively|uncertain|we think|mistaken for|"
            r"might have been|wonder if|isn't|not)\W*$", l) or re.match(r"(?:\?|[ ,]+(?:might|may|could|possibly|probably|perhaps|is tentative|is uncertain|is disputed|we think))\b", r):
            continue
        maker = (
            re.match(
                r"^(?:,? (?:the |our |a )?(?:club |staff |local )?photographer,?)? (?:personally |also |once |"
                r"had )?(?:took|made (?!a print|the print|a copy|the copy|an enlargement)\w+|exposed|shot|snapped|"
                r"captured|photographed|operated|framed|pressed|tripped|set up|used (?:a|the|her|his)|triggered|"
                r"worked the|was behind|stood behind|was the photographer|caught|recorded)\b", r)
            or re.search(
                r"(?:photographer|photographer here is|photo by|photograph by|picture by|portrait by|image by|"
                r"snapshot by|view by|self.portrait by|camera work by|the camera was|shutter was pressed by|shutter by|"
                r"camera operator|from the camera of|from the lens of|photography by|credited photographer|"
                r"photographer listed as|names the photographer as|photographer as|credited as photographer is|"
                r"photographer on the back is|taken by|shot by|made by|snapped by|exposed by|photographed by|captured by|"
                r"camera by|credited to|the work of|behind the camera (?:was|is)|photo credit|photographer is|"
                r"photographer was|photographer named)[: ,]*$", l)
            or re.match(
                r"^'s (?:camera|photograph|picture|shot|self.portrait|photo|portrait|snapshot)\b|^(?:,| is|"
                r" was)? (?:the )?(?:photographer|behind the camera)\b", r))
        if maker:
            a = True
            b |= words(t,
                r"self.portrait|in (?:his|her|their) own (?:picture|shot|photo)|(?:of|including|shows?|photographed|with|"
                r"captured|beside) (?:himself|herself|themselves)|joined the group|in the mirror|in the frame (?:too|"
                r"as well)|(?:herself|himself|themselves) (?:standing|seated|in|at|among|next|beside|between|too)|"
                r"(?:shows|appears?|is) (?:in|among|at|on) (?:his|her|their|the) (?:front|back|edge|left|right|photo|"
                r"picture|group|middle)")
            continue
        if re.match(
            r"^'s\b|^[ ,]+(?:made (?:a|the) print|printed|enlarged|kept|collected|restored|donated|developed|lent|"
            r"loaned|found|bought|owns?|gave|wrote|identified|says|said|published|sent|left|provided|remembers|"
            r"supplied|inherited|copied|credits?|thinks|described|signed|put|brought|preserved)\b", r) and not words(t, r"of (?:himself|herself|themselves)|self.portrait"):
            continue
        if re.search(
            r"(?:printed|enlarged|donated|found|lent|owned|given|supplied|developed|restored|published|copied|"
            r"identified|written|signed|colored|coloured|preserved|annotated) by $|(?:courtesy of|donation from|"
            r"gift from|belonged to|collection of|archive of|donor|printed for|shop of|owned by|named after|"
            r"letter from|thanks to|according to|credits?|published by|taken at|archive of|printed in|donated by|"
            r"belonging to|lender|labeled by|caption by|in the hand of|written by|catalogued by|captioned by|"
            r"listed by|owner|printer|publisher|developer|donated to|presented by) $", l):
            continue
        if re.search(r"(?:at|in|from|outside|inside|near|over|across|towards?|along) (?:old |new |the )?$", l):
            continue
        b = True
    return a, b


def studies(t):
    """Self-report and repeated observation of the same participants."""
    a = words(t,
        r"interview\w*|survey\w*|questionnaires?|focus groups?|self.report\w*|self.assess\w*|diar(?:y|ies)|"
        r"journals?|"
        r"(?:their|weekly|daily|monthly|personal|individual) (?:logs?|reflections?|stories|accounts?)|"
        r"(?:each|they|the) [\w-]+s? (?:rated|described|completed a|told|reported|answered|filled in|explained|"
        r"recalled|kept a)|"
        r"asked (?:[a-z ]{0,40})(?:how|what|which|whether|why|about|to (?:say|report|describe|estimate|list|give|"
        r"rank|rate|recall|explain|name|share|talk|fill|record|reflect|keep))|"
        r"(?:rate|rated|ranked|reported|describ\w*|explain\w*|estimated) (?:their|how|what|which|his|her|whether)|"
        r"self.ratings?|responses to|rating (?:forms?|scales?)|comment cards?|question.sheets?|answered (?:a |"
        r"the |some |written |verbal )*(?:questions?|forms?)|gave (?:their|a) (?:rating|score|account|"
        r"description)|(?:wrote|recorded|filled|sent|told|gave|shared) [^.;]{0,24}(?:how (?:they|often|much)|"
        r"their (?:views?|feelings?|reasons?|own|preferences?|impressions?|experiences?)|their favorite|"
        r"what (?:they|it)|about (?:his|her|their))|feedback|opinions|recollections|open.ended questions|"
        r"respondents|group discussion")
    if words(t,
        r"no (?:one was asked|interviews?|questionnaires?|surveys?|self.report)|without (?:asking|interviewing|"
        r"a survey)|never asked"):
        a = False
    repeat = words(t,
        r"weekly|daily|monthly|fortnightly|annually|yearly|follow.up|followed up|subsequent (?:visit|interview|"
        r"appointment)|over (?:the )?(?:course of )?(?:a|one|several|many|two|three|four|six) (?:year|month|week|"
        r"term|summer|season)s?|at (?:ages?|the ages? of) [^.;]{0,22} and|at both|at intervals|came in again|"
        r"revisited|re.interviewed|tracked (?:them|each|every|the same)|returned|came back|again (?:after|at|in|"
        r"the)|"
        r"(?:next|following|another|later|second|third|separate|different|multiple|successive|consecutive|"
        r"several|two|three|four|five|six|seven|eight|twelve|each|every|per) "
        r"(?:other |working |school |calendar |first )?(?:days?|mornings?|evenings?|nights?|weeks?|weekends?|"
        r"months?|years?|semesters?|sessions?|terms?|visits?|seasons?|mondays?|tuesdays?|wednesdays?|thursdays?|"
        r"fridays?|saturdays?|sundays?|shifts?|summers?|winters?)|"
        r"(?:days?|weeks?|months?|years?) (?:apart|later|afterwards?)|throughout the|over the (?:course|year|"
        r"season|term|summer)")
    once = words(t,
        r"same (?:sitting|day|session|morning|afternoon|visit|evening)|that (?:afternoon|day|evening|morning)|"
        r"(?:one|single) (?:questionnaire|survey|interview|visit|occasion|session|day|morning|sitting|evening|"
        r"afternoon|focus group)|"
        r"once about|different (?:set|group|participants|people|sample|cohort|visitors)|(?:fresh|new|separate|"
        r"independent) (?:random )?(?:sample|group|set|cohort)|"
        r"no (?:attempt|effort|way to|names|record of|identifi\w*)|(?:without|did not|didn't|couldn't|"
        r"never) (?:identify|link|match|distinguish|track|know|follow)\w*|"
        r"could not (?:track|identify|link)|nobody (?:tracked|identified|linked)|not necessarily the same|"
        r"no way (?:of|to)|one sitting|one afternoon|during (?:one|a single)|once only|again (?:an? )?(?:hour|"
        r"minute)|different (?:volunteers|respondents|individuals|children|students) each|anonymous|unrelated|"
        r"cross.sectional|fresh participants|new people|different people|previous (?:month|year|week)")
    aggregate = words(t, r"counted|counts?|totals?|volume|attendance|headcount|crowds?") and not words(t, r"same|each person's|each participant|individual records")
    return a, repeat and not (once or aggregate)


def accounts(t):
    """A delegated request and inability to sign in to an existing account."""
    delegated = words(t,
        r"on behalf of|for someone else|(?:on|for) (?:behalf of )?(?:a|an|our|my|the) (?:new |other |"
        r"temporary )?(?:receptionist|clerk|assistant|intern|contractor|colleague|teammate|member|user|designer|"
        r"friend|manager|coworker|employee|volunteer|staff member)|on (?:his|her|their) behalf|for (?:him|her|"
        r"them)|(?:writing|asking|contacting|reporting|calling|filing|submitting|sending|opening|"
        r"emailing) (?:you |this |in |a (?:ticket|request) )*for (?:my|our|the|a)|"
        r"asked me to (?:write|report|send|call|ask|file|open|contact|submit|pass)|"
        r"(?:his|her|their) (?:saved |own |new |usual |old |staff )?(?:account|login|profile|password|name|"
        r"sign.in|access|code|permissions|email|inbox|address|credentials?|screen|reset|security|first day)|"
        r"(?:he|she|they) (?:still |now |can |can't |cannot |couldn't |is |has |needs? |wants? |isn't |keeps? |"
        r"gets? |doesn't |would |lost |was |tries )[^.;]{0,32}(?:login|log in|sign in|access|see|stuck|locked|"
        r"open|get|unable|denied|account|reset|password|profile|code|blocked|prompt|enter|signed)|"
        r"(?:account|profile|code|access|permissions?|rights|login|invite|credentials|mailbox|password) (?:for|"
        r"to) (?:our |the |my |a |an |another )(?:new )?(?:\w+ )?(?:assistant|staff|receptionist|new hire|"
        r"employee|intern|clerk|editor|partner|colleague|volunteer|teammate|manager|member|client|contractor)")
    role = words(t,
        r"(?:my|our|the|a|one of (?:my|our|the)) [\w -]{1,32} (?:can't|cannot|couldn't|is (?:locked|unable|"
        r"stuck)|has (?:lost|forgotten|been locked)|forgot|keeps (?:getting|seeing)|needs? (?:a|an|help|to))|"
        r"(?:colleague|coworker|supervisor|director|manager|friend|receptionist|assistant|editor|employee|"
        r"accountant|partner|student|intern|teammate|volunteer|client|user|new hire|clerk)'s (?:account|profile|"
        r"sign.in|password|access|login|permissions|code|security)")
    mine = words(t,
        r"i (?:still |also |now |just )?(?:can't|cannot|am unable|need|want|keep|used to|have lost|had|couldn't|"
        r"can already)|i'm (?:stuck|locked|unable|setting)|for me|me to have|my (?:own |usual |saved |"
        r"first )?(?:account|profile|password|sign.in|login|access|allowance)|none of us|we (?:all|each|can't|"
        r"cannot)|let me")
    auth = words(t,
        r"sign[ -]?(?:in|on)|log[ -]?(?:in|on)|authentication|two.factor|verification|password|locked out|"
        r"lockout|unlock|passcode|"
        r"(?:can't|cannot|couldn't|unable to|won't let (?:me|him|her|them|us)|can't even) (?:get|make|open|reach|"
        r"access|enter|log|sign) (?:in|into|past|through|the account|my account|her account|his account|"
        r"their account|the portal|the site)|"
        r"keeps? (?:returning|sending|taking|bouncing) (?:me|her|him|them|us) (?:back )?to|cannot get beyond|"
        r"can't get beyond|locked|stuck (?:at|on) (?:the )?(?:first|welcome)|one.time|verification code|"
        r"account (?:has |is )?(?:expired|unknown)|doesn't (?:recognise|recognize) (?:my|his|her|their)|"
        r"rejects? (?:my|his|her|their) (?:code|usual|staff|email)|regain access|reset link|user unknown|"
        r"credentials?|welcome (?:page|screen)|recovery link|security (?:question|code|key)|code (?:never|"
        r"doesn't|won't|you sent)|(?:account|profile) (?:is |has been )?(?:locked|disabled|unavailable|blocked|"
        r"suspended)")
    other = words(t,
        r"(?:can|able to|lets (?:me|them|her|him)|could|already|successfully) (?:already |still |now |both |"
        r"successfully |always )?(?:log[ -]?in|sign[ -]?in)|"
        r"logged in|signed in|after (?:signing|logging) in|(?:sign|log)[ -]?in (?:works|is fine|is working|"
        r"success\w*)|"
        r"(?:new|first|starter|create|make|set up|creating|setting up|register|registration) (?:an? |their |her |"
        r"his |my |our |new |first |starter )?(?:account|profile|login|sign.in|form)|"
        r"registering|signing up|permissions?|editing rights|file allowance|upload limit|already in (?:my|his|"
        r"her|their|the) (?:account|portal)|once (?:inside|in)|after (?:i|he|she|they|we) (?:sign|log|get) in|"
        r"access to (?:the |my |a )?(?:reports?|folders?|files?|data|tab|page|tools?|settings)|never (?:had|"
        r"used) (?:an? |the )?(?:account|portal)")
    return delegated or (role and not mine), auth and (not other or words(t,
        r"none of us|nobody can|no.one can|(?:no longer|now can't|not able to|can't|cannot|unable to|couldn't|"
        r"won't let (?:me|her|him|them)) (?:sign|log|get) (?:in|into|past)|used to (?:sign|log|get) in"))


def deliveries(t):
    """Delivered price to the buyer, and supplier recovery for reuse."""
    delivery = (
        r"deliver\w*|transport\w*|carriage|freight|ship(?:ping|ment|ped)?|postage|trip|unload\w*|haul\w*|driv\w*|"
        r"van|courier|send\w*|bring\w*|to (?:your|the) (?:door\w*|address|premises|shop|warehouse|office|site|"
        r"store|kitchen|stall|studio|bakery|workshop|gallery|school|factory|bookstore)")
    included = (
        r"includ\w*|cover\w*|free|part of|within|in (?:our|that|this|the|your) (?:\w+ )?(?:price|bill|rate|"
        r"amount|quote|total|estimate|cost)|already paid|on us|at our (?:cost|expense)|built in|our expense|"
        r"we(?:'ll| will)? (?:pay|absorb|bear)|no (?:additional|extra|delivery|shipping|further|"
        r"separate) (?:cost|charge|fee)|nothing extra|no charge|without (?:any )?(?:extra|additional)|all.in|"
        r"delivered price")
    extra = (
        r"not includ\w*|exclud\w*|without (?:delivery|shipping)|doesn't (?:include|cover)|only (?:goes|covers)|"
        r"last (?:leg|mile)|depot|terminal|collection point|(?:need|have) to (?:arrange|collect|pick)|"
        r"check\w* if|if (?:you|the order) (?:spend|order|meet|reach|qualify|fall|live)|outside (?:our|the) zone|"
        r"haven't checked|subject to|(?:before|plus) (?:freight|delivery|shipping)|for pickup|pickup only|"
        r"separately|on top|(?:costs?|charged?|billed?) extra|additional charge|extra (?:cost|fee|charge)")
    a = any(words(c, delivery) and words(c, included) and not words(c, extra) for c in clauses(t))
    a |= words(t,
        r"(?:deliver\w*|ship\w*|postage|van|transport|freight|trip|your door\w*)[^.;]{0,24}(?:at no (?:cost|"
        r"charge)|already in|paid for|no more|no surcharge|doesn't cost|is free|won't cost|part of the|"
        r"at that (?:price|rate))|(?:we|our driver)(?:'ll| will)? (?:bring|deliver|send|drop|drive|"
        r"take) [^.;]{0,35}(?:to your|right to|all the way to)[^.;]{0,34}(?:price|rate|quote|total|cost)|"
        r"price (?:is |stands )?(?:for |to )?(?:your door|delivery|delivered)|(?:price|quote|total|rate) (?:is |"
        r"will be )?(?:all in|door.to.door)")
    if words(t,
        r"additional (?:shipping|freight|delivery)|delivery (?:is |will be )?(?:extra|separate|additional|"
        r"not included)|(?:not|doesn't|does not|excluding) (?:cover |include |including )?(?:freight|delivery|"
        r"postage|transport|shipping)|(?:freight|delivery|postage|transport|shipping) (?:not |is not |"
        r"isn't )?(?:billed |charged )?(?:separate\w*|extra|additional)|qualify if|only if|if your order|(?:you|"
        r"your shop) (?:still )?(?:pay|pays|cover|must pay) (?:for )?(?:the |your )?(?:courier|postage|freight|"
        r"last|shipping|delivery)|last leg|last mile|haven't checked|unsure|not sure|not (?:yet )?sure if|"
        r"you(?:'ll| will| would)? (?:need to )?(?:collect|pick up|arrange) (?:the )?(?:goods|order|delivery|"
        r"freight|rest|final|last)|as far as (?:the|our) depot"):
        a = False
    recover = words(t,
        r"take (?:the |our |your )?(?:empty |used )?(?:crates|bottles|bins|jars|trays|tubs|sacks|boxes|"
        r"containers|packaging) (?:with|when|on|away)|takes? (?:them|it) with|driver (?:can |will )?(?:return|"
        r"bring|take)|collect\w*|pick\w* (?:\w+ )?up|pickup|retriev\w*|recover\w*|tak(?:e|es|"
        r"ing) (?:[^.;]{0,36} )?(?:back|away|home)|bring\w* (?:\w+ )?back|fetch\w*|exchange\w*|swap\w*|"
        r"return trip|take.back|come (?:round|back) for|carry (?:\w+ )?back")
    reuse = words(t,
        r"re.?us\w*|refill\w*|another (?:fill|trip|use|batch|round|load|delivery|customer|order|shipment)|"
        r"(?:fill|use|ship|send|pack|load|put|out) [^.;]{0,25}(?:again|next|other|elsewhere)|(?:for|on) (?:our |"
        r"the |your )?(?:next|other|future|more|new) (?:orders?|shipments?|deliveries|customers?|batches|run|"
        r"load|trip|round)|wash\w*|clean\w*|reissue\w*|circulation|in rotation|reuse|use again|used (?:on|for|"
        r"in) (?:our|the|a|other)|another round|refilled|recirculat\w*|back (?:on|into) (?:our|the) (?:route|"
        r"round|line)|put (?:them|it) (?:to work|back)|next order|loaded again|back into service|back in use|"
        r"rotat\w*|returnable")
    customer = words(t,
        r"(?:you|buyers?|customers?) (?:can |may |must |have to |need to |would |will |to )?(?:bring|take|send|"
        r"mail|post|return|drop|carry|reuse)|(?:bring|send|mail|post|drop) (?:them|it|the empties) (?:back|off)|"
        r"by (?:post|mail)|no (?:pickup|collection)|never (?:collect|pick)|(?:don't|won't|can't) (?:collect|pick|"
        r"take)|(?:dispose|disposal|recycl\w*|compost\w*|scrap|waste|landfill)")
    return a, recover and reuse and not customer


def returns(t):
    """A cash or payment reversal request and a completed hand-back to the merchant."""
    cash = words(t,
        r"refund\w*|reimburs\w*|money back|cash back|charge\w* (?:reversed|back|cancel\w*)|reverse\w* (?:the|my|"
        r"that|this) (?:payment|charge|transaction)|"
        r"(?:price|payment|amount|balance|money|cost|purchase|paid|difference|deposit|value|cash|funds|charge|"
        r"sum|fee)[^.;]{0,34}(?:back|reversed|returned|credited|restored)|"
        r"(?:return|send|pay|give|credit|transfer|put|restore|repay|reverse|cancel|"
        r"reimburse)\w* [^.;]{0,44}(?:what i paid|my (?:card|account|bank|money|payment|cash)|the (?:price|cost|"
        r"money|amount|difference|payment|charge)|original (?:payment|card)|to (?:my )?(?:card|bank|account))|"
        r"to (?:the|my) (?:original |credit |debit )?(?:card|bank account|payment method)|pay me back|paid back|"
        r"back on (?:my|the) card")
    declined = words(t,
        r"i (?:can |will |would )?(?:cover|pay) the difference|and pay the difference|before i (?:buy|order)|"
        r"if i (?:buy|order|return)|do you (?:offer|allow|give|issue|have)|refund policy|whether (?:you|i)|"
        r"(?:don't|do not|didn't|won't|not|no|without|instead of|rather than|in place of|"
        r"prefer [^.;]{0,28} to) (?:want |need |asking for |looking for |after |a |any |my |the |cash |full |"
        r"getting |requesting |to |seeking )*(?:refund|money|payment|cash|reimbursement|charge)|"
        r"(?:refund|money back|cash back) (?:isn't|is not|isn't what|is unnecessary|is out)|"
        r"(?:already|you've|you) (?:refunded|reimbursed)|(?:give|send|take|prefer|want|"
        r"like)[^.;]{0,31}(?:voucher|credit note|store credit|shop credit|gift card|exchange|replacement|"
        r"new one) instead")
    handover = words(t,
        r"(?:cashier|employee|manager|assistant|clerk|staff|shop|desk|branch|store|"
        r"salesperson) [^.;]{0,40}(?:gave|issued|printed|provided|handed) [^.;]{0,18}receipt|(?:handed|gave|"
        r"passed|returned|brought|took|left|delivered) [^.;]{0,34} (?:back )?(?:to|with|at) (?:a |one of |your |"
        r"the )?(?:member of staff|sales assistant|sales clerk|employee|staff member|server|cash register|till|"
        r"outlet|receptionist)|(?:you|your \w+) (?:have |already |has )*(?:confirmed|acknowledged|emailed|"
        r"told me|wrote) [^.;]{0,45}(?:receipt|arriv\w*|back|delivered|received|got|reached|gotten|checked in)|"
        r"signed for|checked in|accepted (?:it|my|the|them)|received (?:it|my|the|them|your|at|back)|(?:you|"
        r"your \w+|store|shop|warehouse) (?:have|has|got|took|now has|already (?:have|has|took)) (?:it|the|my|"
        r"these|them|that|those|had|received|accepted|got|both|all)|"
        r"(?:handed|left|gave|took|brought|returned|dropped|passed|carried|delivered|took|gave|"
        r"brought) [^.;]{0,54}(?:store|counter|cashier|manager|desk|shop|branch|staff|warehouse|depot|you\b|"
        r"assistant|employee|clerk|salesperson)|"
        r"(?:clerk|manager|counter|cashier|desk|staff|assistant|employee|branch|team|shop|store|warehouse|"
        r"reception|depot|salesperson|you) [^.;]{0,26}(?:took|accepted|received|collected|logged|scanned|checked|"
        r"signed|confirmed|acknowledged|has|have) (?:it|the|my|them|that|in|receipt|delivery|arrival)|"
        r"(?:arrived|back|returned|received|delivered|delivery|scanned|logged|reached|sitting|is|are) (?:safely |"
        r"already )?(?:in|at|to|by|with|inside|into) (?:you|your|the|a) (?:return\w*|warehouse|desk|counter|shop|"
        r"store|branch|depot|staff|hands|office|center|centre)|"
        r"(?:reached|back with|returned to) you|return receipt|proof of delivery|confirmed receipt|"
        r"confirmation of receipt|arrived back|return (?:was |is |has been )?(?:received|delivered|accepted|"
        r"processed|logged)")
    transit = words(t,
        r"not (?:yet )?(?:arrived|back|received|delivered|reached)|(?:hasn't|haven't) (?:yet )?(?:arrived|got|"
        r"received|reached|been delivered)|in transit|on (?:its|the) way|(?:courier|driver|carrier|"
        r"postman) (?:picked|collected|took|has)|(?:i'll|can|will|plan to|going to) (?:return|bring|drop|send|"
        r"hand)|when (?:it|they) (?:arrive\w*|reach\w*)|(?:parcel|post|pickup) locker|tracking (?:only|still)|"
        r"post office|(?:never|not) reached")
    return cash and not declined, handover and not transit


def recipes(t):
    """Use food carried over from a prior meal. Freeze the resulting dish for later."""
    a = words(t,
        r"left[ -]?over\w*|left (?:after|from|at|in|once|when|behind|on)|(?:have|had|you've got|some|any|"
        r"still)[^.;]{0,38} left|"
        r"last (?:night|week|weekend|sunday|saturday|evening)|yesterday\w*|earlier (?:meal|batch|dinner|"
        r"in the week)|day.old|"
        r"(?:surplus|extra|spare|remaining|reserved|uneaten|unserved|excess|too much|too many|made more|"
        r"didn't finish|didn't eat|couldn't finish|remains of|remainder of|scraps? of|odds and ends|going spare|"
        r"cooked too|what's left|what remains|that was left|more than (?:we|you|i) (?:ate|needed|could)|"
        r"not eaten|did not (?:finish|eat)|wasn't eaten|nobody finished|wasn’t used|after (?:the|a|your|"
        r"our) (?:meal|lunch|dinner|party|picnic))|"
        r"(?:save|saved|reserve|keep|hang on to|put aside|set aside|rescue) [^.;]{0,50}(?:from|after|when|dinner|"
        r"lunch|supper|breakfast|roast|yesterday)|"
        r"from (?:the |our |your |a )?(?:roast |sunday |saturday |family |previous |holiday |other |"
        r"earlier )?(?:dinner|supper|lunch|brunch|breakfast|weekend|roast|meal|party|barbecue|picnic|"
        r"night before|day before)")
    if words(t,
        r"extra (?:virgin|flavo\w*|time|hour|minutes?|crisp|rich|portion\w* to freeze)|(?:extra|spare) (?:batch|"
        r"serving|portions?) (?:for|to)|(?:start|make) from scratch|no leftovers"):
        a = False
    cold = words(t,
        r"freez\w*|(?:can|may|be|are|kept|well|once|keep|store|stored|later|best|then|better|suitable) frozen|"
        r"frozen (?:after|for|once|until needed|in portions|and reheated)|defrost\w*|thaw\w* (?:and|"
        r"before) reheat\w*")
    later = words(t,
        r"later|future|another|ahead|next|busy|for (?:days|weeks|months|up to|upwards|a month|the week)|"
        r"reheat\w*|portions?|freezer|freezes (?:well|beautifully)|freeze (?:well|beautifully)|after (?:baking|"
        r"cooking|frying|assembly|cooling)|baked|finished|cooled|cooked")
    component = words(t,
        r"empty|before (?:filling|cooking|baking|assembling|using|finishing|making|you)|only (?:the |freeze)|"
        r"(?:freeze|frozen) (?:the )?(?:dough|batter|sauce|stock|base|filling|crust|pastry|shells) (?:before|"
        r"alone|in advance|separately|first)|(?:freeze|chill|frozen) [^.;]{0,32}until (?:firm|solid|slushy|set|"
        r"hard|icy)|do(?:n't|esn't| not) freeze|can't be frozen|not (?:for|suitable for) (?:the )?freez\w*|"
        r"serve (?:it )?immediately|straight away")
    return a, cold and later and not component


def events(t):
    """Hands-on creative participation, and admission without prior booking."""
    invite = (
        r"(?<!\w)(?:^|[.,;!:] |to |can |will |may |and |then |you |let's |help |or |come |try |learn to |how to |"
        r"a chance to |an opportunity to |invited to |chance of |everyone |visitors |your turn to |participants |"
        r"guests |yourself |together |we |attendees )")
    activity = (
        r"(?:act|sing|play|perform|performing|dance|dancing|doodle|craft|sew|write|print|draw|paint|painted|"
        r"sketch|sculpt|arrange|stitch|fold|bind|film|tell|carve|compose|improvise|build|create|record|weave|"
        r"decorate|assemble|try|shape|design|rehearse|recite|read aloud|speak|screen.print|cut|take a turn|"
        r"have a go|work on|learn|make|take|contribute|add|put together|play along|mould|mold|perform|direct|"
        r"bring|produce|choose|edit|write|pot|model|invent|help make|knit|embroider|paste|throw|collage|join)\b")
    active = False
    for s in clauses(t):
        if words(s,
            r"spectators? only|audience only|only (?:watch|listen)|just (?:watch|listen)|demonstration only|"
            r"watch (?:how|as|the|our|a)|hear (?:our|the|a)|see (?:the|a|our) [\w -]{1,20} (?:at work|perform|making|"
            r"paint)|listen to|no (?:chance|opportunity|hands.on)") and not words(s, r"your (?:own|turn)|try|take turns|join in|have a go"):
            continue
        direct = re.search(invite + activity, s)
        creative = words(s,
            r"workshop|open mic|sing.along|hands.on|(?:make|bring|build|design|paint|print|bind|create|record|write|"
            r"weave|shape|decorate|construct|draw) your own|join (?:us|in|the (?:band|choir|dancers|artists|circle))|"
            r"take turns|act out|tell (?:a|your) story|share (?:your|a) (?:poem|piece|story)|contribute (?:a|your)|"
            r"help (?:create|paint|build|make|write|finish)|add [^.;]{0,35}(?:to|on) the|try (?:out|your)|have a go|"
            r"bring (?:a|an|your) (?:instrument|guitar|poem|song|story)|take (?:a |your )?part|leave with (?:a|"
            r"your) (?:own|finished)")
        passive = words(s,
            r"(?:make|take|bring|choose|join|try|play|learn|add) (?:your|a|the|our|their|us|at|about|from|"
            r"part in a) (?:seats?|place|friends?|family|picnic|ticket|booking|look|tour|walk|stroll|chance|"
            r"reservation|vote|time|time slot|slot|questions?|favorite|favourite|spot|refreshments?|cushion|blanket|"
            r"lunch|crowd|space|seat|guests?)|join us (?:for|at|on|to (?:hear|see|watch|meet))|bring (?:a|"
            r"your) (?:chair|blanket|lunch)|play (?:runs|starts)|(?:make|take) (?:sure|place)|choose (?:which|who)|"
            r"vote|ask questions")
        if (direct or creative) and (not passive or words(s,
            r"your own|act out|workshop|try your hand|perform|sing along|paint|write|craft|build|create|open mic")):
            active = True
    walk = words(t,
        r"walk[ -]?in\w*|drop[ -]?(?:in|by|ins)|turn up|show up|come along|stop by|on (?:the )?(?:day|night|door|"
        r"spot|arrival)|at (?:the )?(?:door|gate|entrance)|when you arrive|when you get here|as you arrive|"
        r"arrive (?:early|any time|anytime)|just (?:come|arrive|join|bring)|first.come|first served|as (?:space|"
        r"places?) permit\w*|no (?:need to |advance |prior |online |pre.|ticket |time )*(?:book\w*|reserv\w*|"
        r"tickets?|sign.?up|registration|register|apply|notice)|without (?:a |any |an |prior |advance |"
        r"pre.)*(?:book\w*|reserv\w*|ticket\w*|sign.?up|register\w*|registration|notice)|"
        r"(?:booking|reservations?|tickets?|registering|signing up|registration|pre.registration|sign.up) (?:is |"
        r"are )?(?:optional|unnecessary|not (?:required|needed|essential)|recommended but|isn't necessary|"
        r"isn't required)|(?:don't|do not|needn't|won't) (?:need to |have to |need a |need )?(?:buy|book|reserve|"
        r"register|sign up|ticket|reservation)|come (?:whenever|any time)|anyone can join|open table|(?:tickets?|"
        r"places?|seats?) (?:on sale |available )?(?:as|when) (?:you|people|visitors) (?:arrive|come)|"
        r"no need (?:for|to) (?:a |an |any |advance )?(?:ticket|booking|reservation|signup|sign.up|registration)|"
        r"first (?:to arrive|arrivals)|spaces? (?:for|reserved for) (?:people|those) (?:who )?(?:without|"
        r"arriving)|advance (?:booking|reservations?) (?:is |are )?(?:optional|not required|unnecessary)")
    barred = words(t,
        r"no (?:walk.ins?|drop.ins?|tickets? (?:will be )?(?:at|on) the (?:door|day))|(?:can't|cannot|won't|"
        r"don't|not) (?:accept |allow |take |admit )?(?:walk.ins?|drop.ins?|turn up|just come)|(?:walk.ins?|"
        r"drop.ins?) (?:are )?(?:not|won't)|(?:only|must) [^.;]{0,20}(?:on the list|in advance|advance (?:list|"
        r"bookings))")
    return active, walk and not barred


def crafts(t):
    """Previously used inputs given a new purpose, and finished functional goods."""
    old = words(t,
        r"old|aged|discard\w*|worn\w*|retired|used|salvag\w*|broken|split|torn|cracked|rescued|unwanted|"
        r"abandon\w*|used to|once|formerly|previously|second.hand|second life|reclaim\w*|repurpos\w*|outgrown|"
        r"outworn|ruined|vintage|damaged|tattered|thrown away|cast.offs?|empty|scrapped|rusty|rusted|faded|"
        r"shattered|dismantled|waste|landfill|no longer|left over from|pulled from|taken from|recovered from|"
        r"removed from|stripped from|cut from|cut up|saved (?:from|after|over)|peeled from|instead of throwing|"
        r"headed for|bound for|from (?:an? |the |our |last |my )?(?:bottle|tin|cans?|jars?|jeans|curtains?|"
        r"shirts?|sails?|sheets?|door|window|pallet|newspaper|magazines?|tires?|tyres?|tent|bicycle|fence|chair|"
        r"book|truck|car|roof|coat|uniform|dress|trousers|skirt|school|railway|barn|building|floorboards?)")
    new = words(t,
        r"new(?:ly)?|unused|brand.new|never (?:been )?(?:used|worn)|fresh(?:ly)?|just bought|straight from|"
        r"offcuts?|cut.offs?|factory scraps?|leftover (?:fabric|wood|material)|copy|copies|replica|reproduction|"
        r"made to look|looks (?:as though|like)|imitat\w*|vintage style|old.fashioned|old pattern|"
        r"antique (?:look|style)|new stock")
    repair = words(t,
        r"repaired|restored|refinished|reupholstered|mended|polished|repainted|fixed|patched|recovered the|"
        r"replaced (?:one|the)|as (?:a |an )?\w+ again|same use|back in service")
    transformed = words(t,
        r"turned [^.;]{0,50} into|made [^.;]{0,45} into|transformed|became|now (?:a|an|serves|holds|hangs)|"
        r"converted|repurposed|second life")
    functional = words(t,
        r"storage|store\w*|holding|to hold|for (?:holding|keeping|carrying|cooking|playing|children|kids|serving|"
        r"reading|use)|built to|wear\w*|bag\w*|bowls?|plates?|spoons?|stools?|chair\w*|desk\w*|cabinets?|"
        r"shel(?:f|ves)|toys?|games?|checkerboard|chess\w*|cape|shoes?|shoehorn|panniers?|benches?|bench|tables?|"
        r"trunks?|mugs?|cups?|lamps?|lights?|clock\w*|box\w*|boxes|basket\w*|tray\w*|boards?|cushion\w*|cases?|"
        r"coat\w*|hats?|scar(?:f|ves)|aprons?|dresses?|rack\w*|bottles?|belts?|tote\w*|covers?|wallets?|purses?|"
        r"bottles?|planters?|pots?|pouches?|pads?|books?|stands?|tools?|holders?|hooks?|vases?|pillow\w*|"
        r"blankets?|coasters?|mats?|jacket\w*|wheels?|drawers?|costumes?|puppets?|socks?|gloves?|sweater\w*|"
        r"boxes|puzzles?|instruments?|pockets?|organize\w*")
    decor = words(t,
        r"sculpture\w*|ornament\w*|decor\w*|garland\w*|wreath\w*|mobile\w*|wall (?:art|hanging\w*)|hang on|"
        r"hanging (?:in|on|from|above)|artwork|mosaic\w*|display\w*|gallery|exhibit\w*|painting\w*|poster\w*|"
        r"statue\w*|figurine\w*|look at|sit on|installation\w*|diorama\w*|collage\w*|bunting|portraits?|festive|"
        r"for show|purely|for the wall|silhouette\w*|abstract|relief|centerpiece\w*|centrepiece\w*|landscape|"
        r"for a ledge|for the mantel|paper flowers|hanging\w*")
    supply = words(t,
        r"for (?:another|other|you to|someone)|ready to (?:sew|knit|weave|assemble|build|turn)|bundles?|"
        r"packs? of|do.it.yourself|kit\w*|raw materials?|offered as|for (?:makers|crafters|artists|crafts|"
        r"sewing)|not (?:yet |a )?finished|unfinished|waiting to be|supplies|for making")
    return old and (transformed or not (new or repair)), not supply and (not decor or (functional and words(t,
        r"storage|to hold|to store|for (?:children|use|playing|serving)|wear it|functional|doubles as|works as|"
        r"also serves")))


def games(t):
    """A shared team outcome and explicit restrictions on communication."""
    shared = words(t,
        r"everyone|everybody|all (?:the )?(?:players|of us|of you|win|lose|succeed|fail|\w+s win)|whole (?:table|"
        r"group|team)|entire (?:table|group|team)|together|cooperat\w*|jointly|joint (?:effort|goal|victory)|"
        r"we (?:all )?(?:win|lose|succeed|fail|work|must|have to)|no individual|share\w* (?:the |a |one )?(?:win|"
        r"fate|victory|goal|reward|score|outcome|success|objective)|against (?:the )?(?:game|clock|board|time)|"
        r"as a (?:group|team)|group (?:wins|loses|succeeds|must)|(?:one|a) (?:shared|common|collective|joint|"
        r"single) (?:goal|score|win|objective|task)|(?:everyone|group|all|table|team|we) [^.;]{0,25}(?:loses?|"
        r"wins?|succeeds?|fails?)|(?:win|lose|succeed|fail) (?:or lose |or win )?(?:together|as one|as a team|"
        r"as a group)|no one wins unless|nobody wins unless")
    rivals = words(t,
        r"(?:both|two|other|opposing|rival) (?:teams|crews|sides|families)|hidden (?:\w+ )?(?:thief|traitor|"
        r"player|agent|spy|role)|traitor|betray\w*|sabot\w*|one player wins|most (?:points|money|cards|coins|"
        r"tokens)|individual (?:points|scores?|winner)|single winner|only one|first (?:one |person |player |"
        r"team |to |across )\w+|whoever|each (?:player|team) (?:wins|tries|has their own)|beat (?:the others|"
        r"each other|everyone|your|other players)|opponents?|outruns?|highest (?:score|total)|wins (?:alone|"
        r"if (?:the )?(?:rest|others|other|group|team))")
    limited = words(t,
        r"forbid\w*|prohibit\w*|not allowed|nobody (?:may|can|is allowed)|no.one (?:may|can|is allowed)|"
        r"never (?:say|speak|name|tell|mention|show|reveal|use|talk)|"
        r"silence|silent\w*|mute|quiet|without (?:words|talking|speaking|telling|saying|using words)|"
        r"no (?:words?|signals?|talk\w*|communication|speaking|gesture\w*|discuss\w*|pointing|conversation|hints|"
        r"clues|questions|naming)|"
        r"(?:cannot|can't|mustn't|may not|must not|not to|don't|do not|aren't allowed to|refrain from|avoid|only|"
        r"stop) [^.;]{0,35}(?:tell\w*|say\w*|talk\w*|speak\w*|discuss\w*|share|signal\w*|gesture\w*|revea\w*|"
        r"communicat\w*|describ\w*|mention\w*|name\w*|show\w*|ask|word\w*|aloud|point\w*|hint\w*|clue\w*|write|"
        r"answer)|"
        r"(?:allowed|limited|restricted|confined|reduced) to (?:one|two|three|a single|yes|no|gestures|only|"
        r"signals|drawing)|to (?:yourself|themselves|himself|herself|yourselves)|"
        r"(?:only|just|exactly|at most) (?:one|two|three|a single|yes|no|gestures|signals|drawings|nods|pictures|"
        r"by|through) (?:word\w*|clue\w*|sentence\w*|hint\w*|question\w*|sign\w*|answer\w*)|"
        r"(?:words?|gestures?|signals?|talk\w*|communication|discuss\w*|clues?|questions?|conversation|hint\w*|"
        r"answer\w*|nods?|speaking) (?:are |is |can be |may be )?(?:only|banned|not|limited|restricted|must|stop\w*)")
    return shared and not rivals, limited


def volunteering(t):
    """Entire assignment possible remotely, and a continuing commitment."""
    distance = words(t,
        r"from home|at home|your (?:own )?(?:home|house|desk|computer|laptop|living room|kitchen|sofa|chair)|"
        r"home.based|work (?:wherever|anywhere)|from (?:wherever|anywhere)|remote\w*|virtual\w*|online|"
        r"over the (?:internet|phone)|by (?:phone|video|post|mail|e.mail|email|zoom)|via (?:phone|video|post|"
        r"mail|e.mail|email|zoom)|video call\w*|we(?:'ll| will)? (?:send|mail|post|email)|no (?:travel|visit|"
        r"attendance|need to (?:come|travel|visit))|wherever you|without (?:leaving|coming|travel\w*|visiting)|"
        r"in the mail")
    in_person = False
    for s in clauses(t):
        if words(s,
            r"(?:optional|if you (?:like|want)|welcome to|no need|no [\w -]{0,16}(?:travel|visit|meeting|attendance|"
            r"training|collection)|won't need|not (?:required|necessary|compulsory|have to)|never (?:have|need)|"
            r"instead of|don't (?:need|have)|without|needn't)"):
            continue
        if words(s,
            r"in person|in.person|on.site|on location|visit (?:our|the|us)|collect (?:the |your )?\w+ (?:from|at)|"
            r"(?:at|in|to|from|into) (?:our|the|a|local) (?:main |local |central |district |community |town |city |"
            r"village |regional )?(?:office|headquarters|site|station|field|hall|venue|centre|center|library|archive|"
            r"museum|shop|garden|shelter|store|school|park|theatre|theater|room|studio|clubhouse|workshop|campus|"
            r"building|branch|desk|church|gallery|kitchen|warehouse|depot)|"
            r"(?:must|need to|have to|please) (?:attend|collect|come|stop|travel|visit|bring|drop|pick)|come (?:in|"
            r"by|to us)|travel to|physically present|deliver by hand"):
            in_person = True
    recurring = words(t,
        r"weekly|daily|monthly|biweekly|fortnightly|annually|quarterly|yearly|ongoing|on.going|permanent|"
        r"regular(?:ly)?|recurring|long.term|indefinite\w*|full season|throughout|rota|roster|a series of|"
        r"for the (?:whole|entire|next|coming|rest of the|school|academic) (?:\w+ )?(?:year|term|season|weeks|"
        r"months|years|weekends)|"
        r"(?:each|every|most|alternate|on|all|per|once a|twice a|once per|twice per|once every|twice each|one a|"
        r"two a) (?:other |second |third |fourth |first |two |three |few |working )?(?:days?|weeks?|months?|"
        r"fortnight|weekends?|quarters?|years?|seasons?|mondays?|tuesdays?|wednesdays?|thursdays?|fridays?|"
        r"saturdays?|sundays?|issue\w*|meeting\w*|edition\w*|term\w*|evenings?|mornings?|spring|summer|fall|"
        r"winter|autumn|january|june)|"
        r"(?:two|three|several|four|six|twelve|a few) (?:shifts|sessions|meetings|dates|evenings|mornings|"
        r"saturdays|weeks|months)|week after week|once a (?:year|month|week)|take over|for (?:a|one) year")
    one = words(t,
        r"one.off|one.time|single (?:shift|event|day|occasion|task|project|assignment)|only once|just once|"
        r"whole assignment|one of (?:the|\w+) (?:days|shifts|dates|slots)|choose (?:one|a|any)|pick (?:a|one)|"
        r"no (?:ongoing|further|long.term)|no need to return|returning [^.;]{0,30} up to you|optional (?:to )?return")
    return distance and not in_person, recurring and not one


def trains(t):
    """Outbound journey on one train, and outbound journey wholly by rail."""
    # Ignore travel on the return leg and incidental options after arrival.
    out = []
    for s in clauses(t):
        if words(s,
            r"(?:back home|drive us home|bus back|back by|back (?:on|in) (?:a|the)|home by|way (?:back|home)|"
            r"return (?:trip|journey|leg|by|on|home)|returning|bring us home|for the return|homeward\w*|once (?:we|"
            r"you)'re there|after (?:we|you) arrive|once (?:you|we) arrive|optional)") and not words(s, r"outward|outbound|out by|way there"):
            continue
        out.append(s)
    route = " ".join(out)
    railway = words(route,
        r"train\w*|rail\w*|express|platform\w*|station\w*|locomotive|carriage\w*|local|intercity|sleeper|"
        r"railcar\w*|line|tracks?|on board|stay aboard|stay in your seat|terminus|junction")
    other = words(route,
        r"bus\w*|minibus|coach|ferry|ferries|boat|taxi\w*|cab|shuttle\w*|drive|driven|by car|car ride|cars?|van|"
        r"fly|flying|flight|plane|airplane|aircraft|cycle|cycling|bike\w*|bicycle\w*|pedal\w*|sail\w*|ship|"
        r"replacement bus|taxicab|road coach|water taxi|speedboat|tram\w*|motor\w*|by road|replacement service|"
        r"road transfer|hike|on foot (?:between|to the next)|walk (?:several miles|between|across town|"
        r"to (?:another|the next|a different) station)")
    if words(route,
        r"no (?:need (?:for|to take) (?:the |a )?)?(?:bus|ferry|coach|taxi)|(?:bus|coach|ferry) (?:is |"
        r"has been )?(?:cancelled|optional|unnecessary)|(?:buffet|dining|sleeping|restaurant|quiet|last|rear|"
        r"front) car"):
        other = False
    changes = re.sub(
        r"\b(?:no (?:need |reason )?(?:to )?|without (?:having to |a |any )?|never (?:have to |need to )?|"
        r"don't (?:have|need) to |won't (?:have|need) to |doesn't (?:involve |require )?|needn't |"
        r"not (?:necessary to )?)(?:chang\w*|switch\w*|transfer\w*)(?: trains?)?\b", "", route)
    switch = words(changes,
        r"chang(?:e|es|ing)(?: at| trains?| for| to| onto| in| of trains?| twice| once)?|transfer\w*|switch\w*|"
        r"connecting|connection\w*|connect (?:with|to|at)|"
        r"(?:different|another|new|later|next|second|third|other|separate|two|three|four|onward|connecting|"
        r"following) (?:local |regional |fast |morning |evening |branch |main.line |express )?(?:trains?|"
        r"service\w*|express|local|line\w*|departures?)|"
        r"(?:board|catch|take|join|wait for|get on|cross|swap|walk) [^.;]{0,32}(?:another|next|connecting|"
        r"different|second|later)|"
        r"(?:cross|across|opposite|different|other|next) (?:the )?(?:platform|station)|(?:platform|there|"
        r"junction|stop|then|alight|off|meet) (?:for |to |and |then )*(?:the |a |an )?(?:express|local|onward|"
        r"catch|board|join|take)|"
        r"(?:first|one) train [^.;]{0,80} (?:then|and|to take|to catch)|break (?:the |your )?journey|off (?:at|"
        r"there) [^.;]{0,38}(?:catch|board|join|take)")
    single = words(route,
        r"same (?:train|service|express|carriage|seat)|through train|stay (?:aboard|on board|on the train|"
        r"in (?:your|our) seat)|remain (?:on board|aboard|seated)|never leave (?:your|the)|without leaving|"
        r"one (?:and the same )?train all|runs? (?:straight )?through")
    rail = railway and not other
    return rail and (single or not switch), rail


def audio(t):
    """Original location sound and a participant's own recorded account in the edit."""
    recorded = words(t,
        r"record\w*|tap(?:e|es|ed|ing)|captur\w*|microphones?|mics?|sound\w*|field (?:producer|recordist|"
        r"recordings?)|audio|ambien\w*|hear|background|acoustic\w*|track\w*|mix\w*|listen|liv[e]\b")
    material = words(t,
        r"field (?:producer|trip|record\w*|work)|on (?:location|site)|ambient|ambience|location sound|background|"
        r"outside|outdoors|where (?:it|the)|on the spot|"
        r"field sounds?|in the (?:middle|background)|recorded (?:at|in|on|outside)|on.location|from (?:the|"
        r"our) (?:site|scene|location)|rushing|hammer\w*|tools?|engine\w*|laughter|factory|road|rivers?|trees?|"
        r"leaves|waves|sails?|boats?|clocks?|music|thunder|bells?|chime\w*|rattl\w*|chatter|rustl\w*|sounds of|"
        r"footfall\w*|cooking|playing|bustle|squeak\w*|squeal\w*|click\w*|baking|working|crowds?|wind|rain|water|"
        r"waves|birds?|traffic|machinery|machines?|wheels?|bell\w*|horn\w*|door\w*|footsteps?|applause|crowd\w*|"
        r"chants?|noise\w*|clatter\w*|creak\w*|rattl\w*|hum\w*|roar\w*|whistl\w*|song\w*|choir|voices?|"
        r"announcement\w*|working|packing|background|shout\w*|surf|trains?|street\w*|market|harbor|harbour|shop|"
        r"forest|factory|farm|stadium|platform|workshop|construction|in action|in use|operating|performance")
    original = words(t,
        r"we|i|our|my|team|field producer|producer|engineer|reporter|recordist|crew|made on|fresh|"
        r"newly (?:recorded|captured)")
    manufactured = words(t,
        r"made in (?:the )?studio|(?:foley|sound effects?|effects?) (?:from|made|created|library)|(?:library|"
        r"stock|archive|archived|found|old|borrowed|licensed|downloaded|commercial) (?:audio|tape|effects?|"
        r"sound\w*|recording\w*|cassette|clip)|sound library|no (?:new|location|field|on.site|ambient) (?:audio|"
        r"recording\w*|sound\w*)|re.creat\w*|imitat\w*|dramatiz\w*|lost tapes?")
    a = recorded and material and original and not manufactured
    witness = words(t,
        r"(?:he|she|they|her|his|their|my|own|himself|herself|themselves) [^.;]{0,56}(?:account|memories|story|"
        r"remember\w*|describ\w*|recount\w*|recall\w*|explain\w*|experience\w*|tells?\b|voice\w*|reminisce\w*|"
        r"speak\w*|talk\w*|grew|won|made|built|played|saw|heard)|"
        r"interview\w*|recount\w*|recall\w*|remember\w*|reminisc\w*|first.hand|in (?:their|his|her|"
        r"my) own (?:words|voice)|voice (?:memo|note|message)|oral history|witness\w*|(?:tells?|told) (?:us|me|"
        r"the story|his|her|their|how|what)|"
        r"(?:describ\w*|explain\w*|talk\w*|spoke|speak\w*) (?:about |of )?(?:the (?:day|night|time|moment|first)|"
        r"what|why|how|when|his|her|their|playing|being|growing|working|living|building)|"
        r"(?:conversation|recording|clip|chat|discussion|testimony) (?:with|from|of) (?:a|an|one|the|my|her|his|our)")
    omitted = words(t,
        r"(?:without|no) (?:any |human )?(?:voices|speech|interview|spoken|commentary|talking)|(?:using|use|keep|"
        r"kept|hear|include|play) only (?:our|the|my|those|sounds?)|cut (?:his|her|their|the) (?:interview|voice|"
        r"account|story)|(?:left|leaving) [^.;]{0,30} out|(?:actors?|reader|performer|narrator|cast) (?:will |"
        r"to )?(?:read|take|voice|perform|play|describe|tell|recreate)|tapes? (?:are |is |were )?(?:lost|"
        r"missing)|fiction\w*|dramatiz\w*|from (?:the |old )?(?:newspaper|clippings|documents|records|transcripts?)")
    return a, witness and not omitted


def seeds(t):
    """Seed comes from a plant the donor grew. No payment or trade is required."""
    own = words(t,
        r"i(?:'ve| have)? (?:been |personally |also |grew and )?(?:grew|grown|growing|tended|raised|planted|"
        r"started|nursed|cultivated|looked after|cared for|sowed|sown|watered|harvested)|"
        r"we(?:'ve| have)? (?:been )?(?:grew|grown|growing|tended|raised|planted|started|nursed|cultivated|"
        r"looked after|cared for|sowed|sown|harvested)|"
        r"(?:my|our) (?:own |back |front |kitchen |window |balcony |greenhouse |allotment |garden |yard |patio |"
        r"terrace |windowsill |home.grown )?(?:garden|allotment|plot|window\w*|yard|patio|terrace|greenhouse|"
        r"balcony|crop|plants?|vines?|trees?|flowers?|bushes|bed\w*|harvest|own)|"
        r"(?:my|our) [^.;]{0,35}(?:gave|produced|set|yielded|went to) (?:me |us |more |lots of |"
        r"plenty of )?seeds?|(?:grown|raised|planted|tended) (?:by (?:me|us)|here)|home.grown|"
        r"saved [^.;]{0,30} from (?:my|our) (?!friend|neighbou?r|sister|brother|mother|father)\w+")
    other = words(t,
        r"i (?:bought|ordered|purchased)|(?:she|he|they|friend|neighbou?r|sister|brother|father|mother) (?:grew|"
        r"raised|planted|gave|sent|mailed|saved|harvested)|(?:friend|neighbou?r|sister|brother|mother|"
        r"father)'s (?:garden|place|yard|plot|house|greenhouse)|(?:from|at) (?:the |a )?(?:shop|nursery|store|"
        r"library|supermarket|market|seed company|garden center|garden centre)|unopened|sealed|packet i|"
        r"someone (?:left|gave)|bought (?:them|these)")
    free = words(t,
        r"free(?:ly)?|for nothing|nothing (?:owed|needed|required|in return|back|wanted|to pay|at all)|"
        r"no (?:need to \w+|money|payment|obligation|charge|strings|trade|exchange|swap|cost|catch|conditions|"
        r"need for|return)|gift|donat\w*|giv\w* (?:it |them |these |some |all |the seeds? |this |the rest )?away|"
        r"giveaway|help (?:yourself|yourselves)|yours (?:if|for|to)|(?:anyone|whoever) (?:can have|who wants|"
        r"may take|can take|wants)|just (?:ask|take|pick|collect|come|bring (?:a|your) (?:bag|envelope))|"
        r"take (?:as many|what you|all you|some if)|don't (?:need|want|ask|expect) (?:anything|money|a trade)|"
        r"won't (?:charge|ask)|without (?:any )?(?:charge|payment|trade|cost)|on (?:me|the house)|complimentary|"
        r"no swap|no exchange|yours to take|anything in return|(?:give|pass) [^.;]{0,23} (?:to anyone|"
        r"to whoever)|take what you need|take as much|up for grabs|for the taking|won't take (?:money|payment)|"
        r"at no cost|(?:ask|want|need|take|expect|owe) nothing")
    price = words(t,
        r"(?:please|must|need to) (?:pay|bring|give|swap|trade)|in exchange|in return|in trade|(?:looking|hoping|"
        r"want|like) to (?:swap|trade|recover|sell)|cover (?:my|the) (?:cost|postage)|asking for|"
        r"each packet costs|selling|(?:dollars?|pounds?|cents?) (?:each|per)")
    return own and not other, free and (not price or words(t, r"no obligation|nothing in return|don't (?:need|want|expect)|optional|not required"))


def writing(t):
    """Feedback from another learner, and an actual substantive revision."""
    peer = words(t,
        r"class[ -]?mates?|(?:fellow|other|another|one|two|several|the|my|a) (?:student\w*|pupil\w*|learner\w*|"
        r"writer\w*|kids? in (?:our|my|the) class)|peer\w*|"
        r"(?:writing|class|workshop|reading|critique|review|table|discussion|desk|feedback|group|"
        r"school) (?:partner\w*|buddy|group|circle|mates?)|(?:my|our|a) partner|"
        r"(?:person|student|writer|girl|boy|kid|someone|friend|pair) (?:beside|next to|sitting|opposite|in my|"
        r"in our|in class|at (?:my|our))|others in (?:my|our|the) (?:class|group|workshop)|(?:traded|swapped|"
        r"exchanged) (?:papers|drafts|stories|essays)|students? (?:read\w*|who|in|beside|from|at|next|said|told|"
        r"offered)|(?:partner|student|someone|friend) (?:in class|in (?:the |our |my )?(?:class|group|workshop)|"
        r"who (?:read|reviewed))|(?:in|from) (?:our|my) (?:class|workshop|writing circle|writing group)")
    no_feedback = words(t,
        r"(?:no.one|nobody|never|haven't|hasn't|didn't|did not|not yet) [^.;]{0,28}(?:said|comment\w*|respond\w*|"
        r"feedback|shown|read|seen|suggest\w*|show\w*|hear\w*)|before (?:anyone|my classmates)|(?:will|"
        r"going to) (?:show|share|ask|trade|swap)|gave (?:my|a|the) (?:partner|classmate) (?:some )?feedback")
    edits = (
        r"rewr(?:ote|itten)|revis(?:ed|ing)|cut|mov(?:ed|ing)|add(?:ed|ing)|drop(?:ped|ping)|remov(?:ed|ing)|"
        r"delet(?:ed|ing)|"
             r"replac(?:ed|ing)|expand(?:ed|ing)|shorten(?:ed|ing)|rewor(?:ked|ding|ded)|redid|rearrang(?:ed|ing)|"
             r"changed|switched|turned|converted|split|combined|merged|reordered|swapped|inserted|explained|filled|"
             r"gave|given|"
             r"brought|worked in|included|introduced|built|chosen|chose|picked|threw out|took out|left out|got rid of|"
             r"put in|put [^.;]{1,32} (?:first|last|before|after|instead|at the (?:start|end))|"
             r"restructured|reorganized|recast|opened|started|ended|rephrased|trimmed|revised|fleshed|clarified|provided|"
             r"wrote (?:a )?(?:new|another|different|extra|longer|shorter)|made (?:it|the|a|my)|now (?:have|has|"
             r"starts?|ends?|begins?|opens?|tells?|shows?|uses?|includes?|reads?|describes?)")
    revised = False
    for s in clauses(t):
        if words(s,
            r"(?:haven't|hadn't|didn't|not|never|won't|don't|could|might|should|would|want to|like to|plan to|"
            r"decided to|going to|intend to|about to|thinking of|suggest\w*|asked me to|consider\w*|next time|i'll|"
            r"will|made a note|think about|told me to)[^.;]{0,30}(?:chang\w*|revis\w*|rewrit\w*|cut|mov\w*|add\w*|"
            r"dropp?\w*|remov\w*|delet\w*|replac\w*|put|turn\w*|try|make|rework\w*|write|swap\w*)|unchanged|"
            r"as it was|from scratch"):
            continue
        if words(s,
            r"commas?|punctuation|spelling|misspell\w*|grammar|typos?|apostrophes?|quotation marks|capital\w*|"
            r"periods?|font\w*|spacing|margins?|line breaks|layout|page numbers?|format\w*|indent\w*|underlin\w*|"
            r"full stops?|proofread\w*|made a note|gave away|gave (?:me|us)|made (?:me|her|him|them) (?:laugh|think|"
            r"cry|smile)|a list of|handed out"):
            continue
        if words(s, edits):
            revised = True
    return peer and not no_feedback, revised


def minutes(t):
    """Assigned future responsibility and a positive group decision at the meeting."""
    action = words(t,
        r"(?:agreed|offered|promised|volunteered|undertook|committed|consented|pledged|due|instructed|directed|"
        r"assigned|asked|invited|designated|requested|appointed|nominated|expected|tasked|delegated|"
        r"authorized) (?:[\w-]+ ){0,5}(?:to|with) (?!approve|adopt|accept|endorse|support|reject|go ahead|defer|"
        r"postpone|change the name)\w+|"
        r"(?:took|accepted|given|taking|has) (?:on |charge of |the )?(?:responsibility|task|job|action|lead)|"
        r"responsible for|(?:in|into|to) (?:the )?hands of|(?:tasked|charged) with|assigned to|"
        r"(?:\w+|team|group|chair|secretary|organizer) (?:is|are|was|were) (?:now )?to (?!be|remain|stay)\w+|"
        r"\w+ (?:will|'ll|must|shall|is going to|are going to|plans? to|has to|needs? to|has agreed to) (?!be |"
        r"take place|remain|continue to|have |open |close |begin |run |start |end |meet |happen )\w+|"
        r"(?:asked|instructed|directed|told|assigned|left|gave) [^.;]{0,36} (?:to|in charge of|the task of|"
        r"responsibility for)|put [^.;]{0,28} in charge|(?:follow.up|action|task|job|work) (?:goes|went|fell|"
        r"belongs|assigned) to")
    unassigned = words(t,
        r"no (?:one|volunteers?|name|owner|action)|nobody|not (?:yet )?assigned|unassigned|"
        r"without (?:an? )?(?:owner|name|volunteer)|someone (?:will|should|must|needs|ought|to)|(?:has|have|had|"
        r"was|were) (?:already )?(?:been )?(?:completed|done|sent|finished|delivered|distributed|carried out|"
        r"resolved)")
    decision = words(t,
        r"(?:approved|adopted|endorsed|ratified|accepted|agreed on|agreed that|agreed in favour|settled on|"
        r"decided (?:on|that|to)|chose|selected|confirmed|authori[sz]ed|gave (?:the )?(?:go.ahead|approval|"
        r"green light)|signed off|green.lit|passed (?:by|with|unanimously|without)|carried|motion passed|"
        r"proposal passed|was passed|was agreed|voted (?:in favou?r|for|to)|resolved to|by consensus|"
        r"unanimous (?:approval|support|agreement|decision)|consensus (?:on|was reached)|in favou?r of|"
        r"won approval|won the vote|gave (?:its|their) (?:approval|consent|support))|"
        r"(?:members|everyone|board|committee|trustees|council|group|we|all|meeting|attendees|"
        r"team) (?:unanimously |formally |all )?agreed to (?:adopt|change|hold|cancel|proceed|replace|extend|"
        r"accept|approve|go ahead|use|buy|choose|fund|hire|keep|support|move|raise|lower|allow|renew|start|open|"
        r"close|continue|set|run)")
    held = words(t,
        r"no (?:vote|agreement|consensus|decision|resolution|date was chosen)|undecided|failed|defeated|rejected|"
        r"(?:not|never|wasn't|weren't|didn't) (?:yet )?(?:approved?|pass\w*|accepted?|decided?|agreed?|carried|"
        r"adopt\w*|endors\w*)|previously approved|already (?:been )?approved|(?:approved|adopted|endorsed|passed|"
        r"agreed) (?:at (?:the )?(?:last|previous|earlier)|last|earlier|in (?:the )?(?:last|previous)|"
        r"a month ago|yesterday)|(?:deferred|postponed|put off|tabled) (?:the )?(?:vote|decision|motion|"
        r"proposal)|(?:discussion|consideration) only")
    return action and not unassigned, decision and not held


def books(t):
    """A translated text, and actual reading of some of it by its original writer."""
    translated = words(t,
        r"translat(?:ion\w*|ed|ing)|render(?:ing|ed)|into english|originally (?:in|written in)|first (?:written|"
        r"published) in|english (?:version|edition|adaptation|recording|text) (?:of (?:the |an? )?|"
        r"from )?(?:french|german|italian|polish|japanese|dutch|spanish|korean|portuguese|arabic|chinese|russian|"
        r"danish|greek|swedish|norwegian|turkish|welsh|hindi|hebrew)|from (?:the )?original (?!english)\w+")
    english = words(t,
        r"original (?:english|text in english)|english original|written (?:originally )?in english|"
        r"first (?:appeared|published|written) in english|originally (?:written )?in english|"
        r"english.language original|untranslated|no translation")
    writer = (
        r"(?:authors?|writers?|novelists?|poets?|essayists?|playwrights?|biographers?|memoirists?|co.authors?|"
        r"co.writers?|creators?|storytellers?|journalists?|historians?|composers?|(?:wo)?m[ae]n who wrote|"
        r"(?:person|people|sisters?|brothers?|pair|couple|team|duo) (?:who|that) (?:wrote|created))")
    read = (
        r"(?:read\w*|narrat\w*|voic\w*|perform\w*|recit\w*|speak\w*|record\w*|takes? (?:the|a|turns?)|delivers?|"
        r"handles?|lends? (?:her|his|their) voice)")
    b = False
    for s in clauses(t):
        if not words(s, writer + r"|wrote|written by|(?:his|her|their|my) own"):
            continue
        if words(s,
            r"(?:preface|foreword|afterword|welcome\w*|interview\w*|greeting\w*|introduct\w*|introduces?|note to|"
            r"message|letter|commentary|discussion|conversation|acknowledge\w*|booklet|bonus|credits?|dedication|"
            r"extra material|trailer|appendix|q.and.a|separat\w*)") and not words(s, r"(?:read\w*|narrat\w*|perform\w*|voic\w*) [^.;]{0,28}(?:chapter|poem|story|scene|verse|passage|section|essay|part|page|dialogue|book)\w*"):
            continue
        if words(s,
            r"(?:not|never|without|doesn't|isn't|only the translator) (?:read\w*|narrat\w*|voic\w*|perform\w*|"
            r"the author|the writer)|author's (?:daughter|son|friend|wife|husband|brother|sister|partner|voice actor)"):
            continue
        b |= words(s, writer +
            r" (?:personally |also |herself |himself |themselves |still |actually |even |alone |will |has |have |"
            r"both |each |and )*" + read
                   + r"|" + read +
                       r" by (?:its |the |one of the |both |original |a |an |book's |story's |novel's |one of its |one of |his |"
                       r"her |their )*" + writer
                   + r"|" + read + r" (?:[^.;]{0,40} )?(?:own|himself|herself|themselves)|(?:who|that) wrote [^.;]{0,32} " + read
                   + r"|(?:wrote|written by|author|writer)[^.;]{0,65}(?:and|also|who|returns to) " + read
                   + r"|(?:author|writer).(?:read|narrated)|(?:his|her|their|its) own voice")
    return translated and not english, b


def accommodation(t):
    """Exclusive outdoor area, and guest access to a stovetop."""
    outdoor = (
        r"outdoor\w*|outside|garden\w*|balcon\w*|terrace\w*|courtyard\w*|yard\w*|backyard|lawn|patio\w*|deck\w*|"
        r"porch\w*|verand\w*|roof\w*|orchard|court|paved area|grass\w*|sundeck|loggia|sit.out|enclosed space")
    private = (
        r"private|sole(?:ly)?|exclusive\w*|yours|alone|own|secluded|reserved|just (?:for )?you|only (?:you|"
        r"for you|accessible|your|to you|the occupants|the guests staying)|nobody else|no (?:other|one else)|"
        r"unused by|unshared|not shared|all to yourself|only by you|for you only|belongs to|to yourselves|"
        r"no one shares")
    public = (
        r"shared|common|public|for (?:all|everyone|other)|other guests (?:can|may|use)|owners? only|"
        r"for (?:the )?(?:owners?|hosts?|family|staff)|no (?:private|outdoor|access)|no (?:balcony|outside|"
        r"terrace|patio|garden)|not (?:a |your )?(?:private|exclusive\w*|own)|access (?:is )?(?:not|restricted)|"
        r"cannot (?:use|access)|can't (?:use|access)|looks? (?:onto|out on|over)|across the road")
    stove = (
        r"hob\w*|stove\w*|burners?|cook[ -]?tops?|hot[ -]?plates?|(?:induction|electric|cooking|gas|portable|"
        r"ceramic|kitchen|two|single|double|four|one|propane|cooker) (?:cooking )?rings?|induction (?:unit|plate|"
        r"surface|pad|cooker|element)|gas (?:range|cooker|flame)|electric (?:range|cooker)|range cooker|"
        r"camping cooker|cooking surface|portable cooker")
    off_limits = (
        r"no (?:\w+ )?(?:hob\w*|stove\w*|burner\w*|cook\w*|rings?|hotplate\w*|gas|induction|kitchen)|"
        r"without (?:a |an )?(?:stove|hob|burner\w*|cook\w*|rings?|gas|hotplate)|(?:owners?|hosts?|staff|chef|"
        r"family|innkeeper) (?:(?:will|can) (?:cook|use|prepare|make)|only|alone|use\w*|do\w*|cook\w*|prepare\w*|"
        r"make\w*)|(?:staff|host|owner|family|chef).only|for (?:the )?(?:owners?|innkeeper|hosts?|staff|family|"
        r"chef)|no guest access|(?:only|solely) (?:for|used by) (?:staff|hosts?|owners?|the (?:family|owner|"
        r"staff))|not (?:available|permitted|for|allowed|working|usable)|unavailable|can't|cannot|off limits|"
        r"out of (?:order|service)|disconnected|decorative|display only|isn't (?:available|working)|(?:don't|"
        r"doesn't) (?:have|include|allow)")
    a = b = False
    for s in clauses(t):
        if words(s, outdoor) and words(s, private) and not words(s.replace("not shared", ""), public):
            a = True
        if words(s, stove) and not words(s, off_limits):
            b = True
    return a, b


def predict(job, text):
    """Return the two owner decisions in A, B order."""
    s = normalize(text)
    a, b = FAMILIES[job](s if job == "p04" else s.lower())
    return str(int(bool(a))) + str(int(bool(b)))


FAMILIES = {
    "p01": bugs, "p02": patches, "p03": retests,
    "p04": photographs, "p05": studies, "p06": accounts,
    "p07": deliveries, "p08": returns, "p09": recipes,
    "p10": events, "p11": crafts, "p12": games,
    "p13": volunteering, "p14": trains, "p15": audio, "p16": seeds,
    "p17": writing, "p18": minutes, "p19": books, "p20": accommodation,
}
