# Bramble & Bit returns desk

Work down the rules once, ask only for facts you need at the current step, and keep going after a provisional choice because later rules can replace it.

Our stores share a repair bench, a packing room and a club ledger. Each has agreed to take responsibility for certain returns. These arrangements explain why a change in how the customer got an item can change who handles it, even for two identical sales.

## What to send

Send exactly one JSON object with three string fields and nothing else. Here is a complete example.

```json
{"action": "refund", "fee": "packing", "sign": "clerk"}
```

For a return we take back, choose one action. Use `refund` for money back, `credit` for shop credit or `exchange` for another item. The fee is `none`, `service` or `packing`. The one person who signs is the `clerk`, `mechanic` or `manager`. Use the lower-case words exactly as printed.

Two actions end the process immediately. Send `{"action":"decline","fee":"none","sign":"none"}` when told to decline. Send `{"action":"ask","fee":"none","sign":"none"}` when a required fact is missing. The desk will follow up separately. Never include a question or the name of the missing fact in the answer.

## How to read a message

A fact is missing if it is absent or the writer says it is unknown. An explicit no counts as an answer. Never infer a missing fact from another one. For example, even someone who knows the exact amount paid can have lost the receipt. Ignore personal arrangements and other incidental details.

Whenever a rule says to require something, check it at that point, even if the choice seems settled or a later rule might undo the effect. A missing required fact stops everything and erases all earlier choices. A conditional requirement applies only inside its stated branch. Keep facts already supplied for later use. A rule that gives no new instruction for this case leaves existing choices alone.

## The rules

1. **Check the sale date.** Require the number of days since purchase. Decline if it exceeds 60. At exactly 60 days the record is still on file. We date the record from the sale even if the parcel arrived much later. Once that record expires we close the case without looking for any other facts.

2. **Locate the sale.** Require both the purchase channel and whether the customer can supply the receipt. Once both facts are known, online orders pass this check because they have a separate register. An in-store purchase with a receipt also passes. For an in-store sale without a receipt, decline if more than 14 days have passed. Otherwise, for this in-store sale without a receipt, require current club membership status. Decline a nonmember and let a member through. The club keeps a separate copy of counter sales through day 14.

3. **Start the action.** Choose `refund` if the customer has the receipt and `credit` otherwise. A paper receipt and an electronic receipt count equally. The club copy in our register lets us find a sale but doesn't count as the customer's own receipt.

4. **Check the payment batch.** After 21 days change the action to `exchange`, except when the sale was online and the customer lacks the receipt. Keep `credit` in that exception. Our payment batches close at the end of day 21, but the online register can still issue a credit against an order with no receipt.

5. **Check the online handoff.** For every online order require whether it was delivered or collected at a shop. We also use that fact for signatures. If the order was delivered and the customer is returning it at most seven days after purchase, set `exchange` even without a receipt. Our courier reserves replacement stock for that first week. Collection or a sale older than seven days leaves the action alone. Skip this entire rule for in-store purchases.

6. **Open the fee line.** Start with `none`. We bill for at most one kind of work on a return. Each time a rule sets a fee, replace whatever was on this line, even if two departments will do work.

7. **Check for use.** Require whether anyone has used the item. Even a single trial counts. Set `service` for a used item because the bench checks it before we put it back on display. Leave the line alone for an unused item.

8. **Check the original box.** Require whether the customer's return includes the original product box. If the customer confirms they have no original box, set `packing`, even over a service fee. Make an exception when the item is used and the sale is over 21 days old. In that case the bench supplies its own crate and the fee stays as it was. Ignore outer shipping cartons.

9. **Apply the club allowance.** Require current membership status in every case reaching this rule, even with no receipt or no fee. We record club participation on the intake slip. For a member with a receipt, set the fee to `none` unless the item is both used and without its original box. The club covers one kind of work and excludes returns needing both.

10. **Check the bench contract.** Require the item kind. A used powered garden machine always gets `service` here. Our outside mechanic bills for each such inspection, including club jobs. This replaces even a waiver or a packing fee. Manual tools and unused machines keep the existing fee.

11. **Assign a signer.** Start with `clerk`. Each subsequent signature instruction replaces the previous assignment. Only the last person assigned signs the slip.

12. **Route garden equipment.** Set `mechanic` for every powered garden machine. The mechanic keeps the equipment log even for unused machines. A hand tool stays with the clerk.

13. **Check the amount paid.** Require the item's purchase price in dollars. For a price of $120 or more, set `manager`. Our office tracks these sales separately. This applies to both kinds of item and includes exactly $120.

14. **Match counter collections.** If the sale was online, the customer collected it at a shop and they have the receipt, set `clerk` even over the manager or mechanic. The collection desk already holds a matching signed record. Otherwise keep the assigned signer. Send the current action, fee and signer together.
