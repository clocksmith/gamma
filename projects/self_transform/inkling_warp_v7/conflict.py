"""Contradictory evidence across paraphrased witnesses. Development only."""
import json
rule="Send to manual review only when the store and bank DISAGREE about whether the refund is complete. Pending is incomplete. Both pending means no review. Answer YES or NO."
store=[
 ("We've returned the money.","We received your request."),
 ("Reversal completed.","The refund is processing."),
 ("All funds have been paid back.","We're waiting for authorization."),
 ("We issued the full credit.","We'll return it tomorrow."),
 ("Money sent back successfully.","We will send your money shortly."),
 ("The reversal went through.","Your return is being checked."),
 ("We reimbursed you.","Your refund is queued."),
 ("We paid you back yesterday.","The refund is on hold."),
 ("Your credit was processed in full.","We accepted the return request."),
 ("The original charge has been reversed.","Expect a refund soon."),
 ("We have completed reimbursement.","We are preparing your credit."),
 ("You were refunded on Monday.","Your refund was approved but not sent.")]
bank=[
 ("Credit posted.","No credit yet."),
 ("Only the debit appears.","The money is back."),
 ("Refund settled.","No incoming transfer."),
 ("Still pending.","Refund in account."),
 ("We see the deposit.","Nothing has arrived."),
 ("Credit not posted.","The funds have settled."),
 ("Funds available.","No sign of a refund."),
 ("Awaiting settlement.","It cleared on Tuesday."),
 ("Reversal posted.","Authorization only."),
 ("No return payment yet.","Your balance includes the credit."),
 ("Refund received.","Expected credit pending."),
 ("Transaction still open.","Payment credited.")]
data=[]
for i,(a,b) in enumerate(zip(store,bank)):
    for j in [0,1]:
        s=bool((i//2)%2) if i%4 in (0,3) else bool(j^(i%2))
        t=bool(j) if i%4 in (0,3) else bool((i//2)%2)
        text=f"Store: {a[int(not s)]} Bank: {b[int((not t)^(i%2))]} Review?"
        data.append(dict(id=len(data),pair=i+1,part='fit' if i<4 else 'dev',system=rule,text=text,gold='YES' if s!=t else 'NO'))
data+=json.load(open('cases.json'))[-4:]
print(json.dumps(data,indent=1))
