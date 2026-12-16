"""Four generated conjunctions. The lexical generator itself is a perfect control."""

# Each atom has four affirmations, four denials, then three pairs of independent cue lists.
CASES=[
 ("outage",
  (["Customers cannot log in","The site is down","No request reaches the store","Every visitor gets an error"],
   ["Logins work again","The store is serving traffic","Requests now succeed","Nobody is seeing errors"],
   [("offline broken failure unavailable","online functioning normal healthy"),
    ("incident crash interruption broken","recovery operational stable restored"),
    ("unreachable downtime outage inaccessible","accessible success service available")]),
  (["This was a drill","It happened in a rehearsal","We are using fake traffic","The run is a simulation"],
   ["Real users are affected","This is happening in production","These reports are genuine","It happened on the live site"],
   [("simulated mock test sandbox","real genuine actual live"),
    ("fictional pretend practice training","public customer real production"),
    ("synthetic artificial fake exercise","authentic true natural event")])),
 ("evidence",
  (["The author gives a measurement","The report lists a speed","There is a count in the paragraph","We have a numeric estimate"],
   ["The report gives no figures","There is only a personal opinion","The author offers a qualitative view","Only a preference is stated"],
   [("number amount statistic data","belief impression feeling qualitative"),
    ("quantity metric numerical measured","subjective judgment preference opinion"),
    ("score result percentage value","taste idea perspective view")]),
  (["The original table is attached","There is a link to the study","She names her source","We can check the raw records"],
   ["Nobody can trace the claim","There is no citation","The origin is unknown","All supporting material is missing"],
   [("reference proof documentation supported","unsupported missing absent unverified"),
    ("source cited verified evidence","unsourced hearsay uncertain unknown"),
    ("linked backed published recorded","unavailable doubt unchecked anonymous")])),
 ("renewal",
  (["The membership ends tomorrow","The trial expires this evening","My access runs out today","This is the last day of the plan"],
   ["I have a year of access left","The subscription is paid through next year","There are months remaining","My trial just began"],
   [("urgent deadline expiring soon","later distant future renewed"),
    ("ending imminent termination close","beginning fresh extended long"),
    ("last immediate due final","early distant plenty time")]),
  (["The card will be charged automatically","Payments repeat without action","The plan extends itself","Billing rolls over by default"],
   ["Payment needs approval each time","I have to extend it myself","Renewal is manual","I turned off recurring charges"],
   [("automatic recurring scheduled repeat","manual action individual choice"),
    ("automated default continuation subscription","explicit permission separate intervention"),
    ("automatic process routine cycle","personal deliberate required confirmation")])),
 ("transfer",
  (["The export includes private addresses","Names of clients are visible","Each row contains a personal phone number","The list identifies patients"],
   ["Every row is anonymous","The file contains only totals","No person can be identified","All names were removed"],
   [("sensitive personal identity private","anonymous aggregate public statistics"),
    ("identified individual confidential person","anonymized summary grouped sanitized"),
    ("name address customer identifying","totals neutral removed redacted")]),
  (["The recipient works on our team","The file stays inside our office","Only colleagues will see it","It goes to our own department"],
   ["The file goes to another company","Anyone on the internet can read it","It will reach a third party","The destination is a public forum"],
   [("internal employee colleague local","external outside public foreign"),
    ("staff private company team","vendor visitor unrelated stranger"),
    ("coworker internal workplace office","outsider client audience public")]))
]


def examples():
    for k,(name,a,b) in enumerate(CASES):
        for i,u in enumerate(a[0]+a[1]):
            for j,v in enumerate(b[0]+b[1]):
                p,q=(u,v) if (i+j)%2 else (v,u)
                yield k,i<4,j<4,p+'. '+q+'.'


def cue_sets():
    for name,a,b in CASES:
        for left,right in zip(a[2],b[2],strict=True):
            yield left,right
