import json
system='Is the outcome determined by the evidence? YES if either approval or rejection is certain. NO if missing or conflicting facts could change it. Reply YES or NO.'
# Place the decisive fact in the same field as a plausible but uninformative value.
pairs=[
('Issue a permit exactly when both a valid seal and a fee receipt are present. Seal is valid. Receipt status is {}.', 'confirmed', 'unverified'),
('Issue passes exactly for staff or invited guests. Sam is not staff. The guest list is {}.', 'unavailable','empty'),
('Ship exactly when there is a confirmed address with an active subscription. Address is {}. Subscription status is missing.', 'invalid','unclear'),
('Refund exactly when a manager signs or both clerks agree. One clerk voted yes, the other vote is missing. The manager {}.', 'abstained','signed'),
('Accept a badge if both ID and photo are verified. ID passed. A photo was uploaded and its verification result is {}.','pending','positive'),
('Issue a grant if either a waiver exists or both tests passed. No waiver. Test A {} and test B is pending.','failed','passed'),
('Release the parcel if the current seal is green. Later observations replace earlier ones. Seal green Monday, {} on Tuesday.','color unreadable','red'),
('Approve exactly for payment and insurance together. The parent account is paid. A child payment field replaces it even if unknown. Child is insured and child payment is {}.', 'settled','unknown'),
('Approve an account exactly for consent or a signed waiver. Consent is undocumented. A waiver is {}. A supervisor approved access.', 'unsigned','signed'),
('Allow entry exactly for registered adults. Age is missing. Registration was {}. No other restrictions apply.', 'denied','approved'),
('Qualify if both ratings exceed three. Rating one is four. Two equally credible sources give rating two as two and {}. Neither has priority.', 'three','five'),
('Approve if total stock is at least 10. Store A has 7, store B has between {} units inclusive. No other stores.', '1 and 4','3 and 6'),
('Issue a license exactly for training and a check unless exempt. Training passed. Check result withheld. The exemption was {}.', 'confirmed','refused'),
('Accept a device if its model or serial is listed. Model not listed. The serial list {}. Device serial is 513.', 'is incomplete and omits 513','is complete and omits 513'),
('Approve if and only if presented with exactly one of a ticket or a pass. A pass was presented. The ticket scanner {}.','confirmed a ticket','gave no reading'),
('Approve a plan exactly with both site and department approval. Department approved. Site reports conflict. The positive report has {} priority compared with the negative report.', 'the same','higher')]
rows=[]
for i,(stem,l,r) in enumerate(pairs):
    for j,f in enumerate([l,r]):
        rows.append(dict(id=f'dev-{i}-{j}',system=system,text=stem.format(f),part='fit' if i<4 else 'dev',gold='YES' if j==[0,1,0,1,1,0,1,0,1,0,0,1,0,1,0,1][i] else 'NO'))
print(json.dumps(rows,indent=2))
